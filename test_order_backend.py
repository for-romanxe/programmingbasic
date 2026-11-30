from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase

from app import create_app
from OrderBackend import UpdatePaymentStatus, get_connection


class OrderBackendTest(TestCase):
    def setUp(self):
        temp_dir = TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.db_path = Path(temp_dir.name) / "orders.sqlite3"
        self.app = create_app({"TESTING": True, "DATABASE": str(self.db_path)})
        result = self.app.test_cli_runner().invoke(args=["init-db"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.client = self.app.test_client()
        with closing(get_connection(self.db_path)) as conn, conn:
            conn.execute("INSERT INTO Menus VALUES (1, '제육덮밥', '만권화밥', 5000, '/food.png')")
            conn.execute(
                "INSERT INTO ReservationTargets VALUES "
                "(1, '2030-11-30T12:00:00+09:00', '2030-11-30T12:30:00+09:00', 1, 1)"
            )

    def order_body(self, payment_method=None):
        if payment_method is None:
            payment_method = {"id": 0, "body": {"wantFailed": False}}
        return {
            "menus": [{"id": 1, "quantity": 2}],
            "reservation": 1,
            "paymentMethod": payment_method,
        }

    def remaining(self):
        return self.client.get("/api/reservations").json["data"]["list"][0]["remaining"]

    def order_count(self):
        with closing(get_connection(self.db_path)) as conn:
            return conn.execute("SELECT COUNT(*) FROM Orders").fetchone()[0]

    def test_menu_groups_and_order_lookup_match_frontend(self):
        self.assertEqual(self.client.get("/ping").text, "Pong")
        groups = self.client.get("/api/menus").json["data"]
        self.assertEqual([group["name"] for group in groups], ["만권화밥", "숑숑돈까스", "위델가"])
        self.assertEqual(groups[0]["list"][0]["image"], {"src": "/food.png", "alt": "제육덮밥"})
        self.assertEqual(groups[1]["list"], [])

        response = self.client.post("/api/orders", json=self.order_body())
        self.assertEqual(response.status_code, 201)
        order = response.json["data"]
        self.assertEqual(order["totalPrice"], 10000)
        self.assertEqual(self.remaining(), 0)
        checked = self.client.post("/api/orders/check", json={"passphrase": order["passphrase"]})
        self.assertEqual(checked.status_code, 200)
        self.assertEqual(checked.json["data"]["payment"]["status"], 0)

    def test_bitcoin_order_round_trip(self):
        response = self.client.post("/api/orders", json=self.order_body({"id": 1}))
        self.assertEqual(response.status_code, 201)
        data = response.json["data"]
        self.assertRegex(data["payment"]["amountBTC"], r"^\d+\.\d{8}$")
        checked = self.client.post("/api/orders/check", json={"passphrase": data["passphrase"]})
        self.assertEqual(checked.json["data"]["payment"], {**data["payment"], "status": 0})

    def test_requested_failure_has_no_database_side_effects(self):
        response = self.client.post(
            "/api/orders", json=self.order_body({"id": 0, "body": {"wantFailed": True}})
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(set(response.json), {"ok", "error"})
        self.assertFalse(response.json["ok"])
        self.assertEqual(self.remaining(), 1)
        self.assertEqual(self.order_count(), 0)

    def test_concurrent_requests_only_accept_one_order(self):
        ready = Barrier(2)

        def submit():
            with self.app.test_client() as client:
                ready.wait(timeout=5)
                return client.post("/api/orders", json=self.order_body())

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(submit)
            second = executor.submit(submit)
            responses = [first.result(timeout=15), second.result(timeout=15)]
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
        self.assertEqual(self.order_count(), 1)
        self.assertEqual(self.remaining(), 0)

    def test_save_error_rolls_back_order_and_capacity(self):
        with closing(get_connection(self.db_path)) as conn, conn:
            conn.execute(
                "CREATE TRIGGER reject_payment BEFORE INSERT ON Payments "
                "BEGIN SELECT RAISE(ABORT, 'test payment write failure'); END"
            )
        with self.assertLogs("OrderBackend", "ERROR"):
            response = self.client.post("/api/orders", json=self.order_body())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.remaining(), 1)
        self.assertEqual(self.order_count(), 0)
        with closing(get_connection(self.db_path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM OrderItems").fetchone()[0], 0)

    def test_failed_payment_releases_capacity_exactly_once(self):
        order = self.client.post("/api/orders", json=self.order_body()).json["data"]
        passphrase = order["passphrase"]
        with closing(get_connection(self.db_path)) as conn:
            failure = {"passphrase": passphrase, "paymentStatus": 2}
            self.assertTrue(UpdatePaymentStatus(conn, failure)["ok"])
            self.assertTrue(UpdatePaymentStatus(conn, failure)["ok"])
            conflict = UpdatePaymentStatus(conn, {**failure, "paymentStatus": 1})
            self.assertFalse(conflict["ok"])

        checked = self.client.post("/api/orders/check", json={"passphrase": passphrase})
        self.assertEqual(checked.json["data"]["status"], 2)
        self.assertEqual(checked.json["data"]["payment"]["status"], 2)
        self.assertEqual(self.remaining(), 1)
