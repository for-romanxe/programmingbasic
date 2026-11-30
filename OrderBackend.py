# 주문 백엔드 (Order backend)

import random
import sqlite3
import time
from datetime import datetime

# 설정값
BTC_KRW_RATE = 130000000
BANK_GUIDE = "OO은행 000-000-000000 (예금주: D조 식당)"
BITCOIN_ADDRESSES = [
    "tb1qw508d6qejxtdg4y5r3zarvary0c5xw7kxpjzsx",
    "tb1qrp33g0q5c5txsp9arysrx4k6zdkfs4nce4xj0gdcccefvpysxf3q0sl5k7",
]
EXPIRE_SECONDS = 3600


def get_connection(db_path):
    conn = sqlite3.connect(db_path)
    return conn


# 1. 메뉴 정보 제공
def ReadAllMenus(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT menu_id, name, section_name, price, image_path FROM Menus ORDER BY menu_id")
    rows = cursor.fetchall()

    menus = []
    for row in rows:
        menu_dict = {
            "id": row[0],
            "name": row[1],
            "section": row[2],
            "price": row[3],
            "image": {
                "src": row[4],
                "alt": row[1]
            }
        }
        menus.append(menu_dict)

    return {"ok": True, "data": menus}


# 2. 예약 가능 시간 제공
def ReadAllReservationTargets(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT reservation_id, start_time, end_time, capacity, remaining FROM ReservationTargets ORDER BY start_time")
    rows = cursor.fetchall()

    result_list = []
    for row in rows:
        item = {
            "id": row[0],
            "startTime": row[1],
            "endTime": row[2],
            "capacity": row[3],
            "remaining": row[4]
        }
        result_list.append(item)

    return {"ok": True, "data": {"list": result_list}}


# 3. 주문 접수
def MakeOrder(conn, body):
    # 입력값 확인
    if type(body) != dict:
        return {"ok": False, "message": "요청 형식이 올바르지 않습니다."}

    menus = body.get("menus")
    reservation_id = body.get("reservation")
    payment_method = body.get("paymentMethod")

    if type(menus) != list or len(menus) == 0:
        return {"ok": False, "message": "주문할 메뉴가 없습니다."}

    quantities = {}
    for item in menus:
        if type(item) != dict:
            return {"ok": False, "message": "메뉴 형식이 올바르지 않습니다."}

        menu_id = item.get("id")
        quantity = item.get("quantity")

        if type(menu_id) != int or type(quantity) != int:
            return {"ok": False, "message": "메뉴 id와 수량은 정수여야 합니다."}

        if quantity < 1 or quantity > 99:
            return {"ok": False, "message": "수량은 1개 이상 99개 이하여야 합니다."}

        # 같은 메뉴가 있으면 수량 더하기
        if menu_id in quantities:
            quantities[menu_id] = quantities[menu_id] + quantity
        else:
            quantities[menu_id] = quantity

    if type(reservation_id) != int:
        return {"ok": False, "message": "예약 시간대가 올바르지 않습니다."}

    if type(payment_method) != dict:
        return {"ok": False, "message": "결제 수단이 올바르지 않습니다."}

    method = payment_method.get("id")
    # 0: 무통장입금, 1: 비트코인
    if method != 0 and method != 1:
        return {"ok": False, "message": "지원하지 않는 결제 수단입니다."}

    # 무통장입금 실패 시연용 확인
    want_failed = False
    transfer_body = payment_method.get("body")
    if method == 0 and type(transfer_body) == dict:
        if transfer_body.get("wantFailed") == True:
            want_failed = True

    cursor = conn.cursor()

    try:
        # 메뉴 가격 조회 및 총액 계산
        prices = {}
        total_price = 0
        for menu_id in quantities:
            cursor.execute("SELECT price FROM Menus WHERE menu_id = ?", (menu_id,))
            row = cursor.fetchone()
            if row == None:
                return {"ok": False, "message": "존재하지 않는 메뉴입니다."}
            prices[menu_id] = row[0]
            total_price = total_price + (row[0] * quantities[menu_id])

        # 예약 가능 자리 확인
        cursor.execute("SELECT remaining FROM ReservationTargets WHERE reservation_id = ?", (reservation_id,))
        res_row = cursor.fetchone()
        if res_row == None:
            return {"ok": False, "message": "존재하지 않는 예약 시간대입니다."}

        if res_row[0] <= 0:
            return {"ok": False, "message": "선택한 시간대는 마감되었습니다."}

        # 남은 자리 1개 차감
        new_remaining = res_row[0] - 1
        cursor.execute(
            "UPDATE ReservationTargets SET remaining = ? WHERE reservation_id = ?",
            (new_remaining, reservation_id)
        )

        # 중복되지 않는 니모닉 숫자 4개 뽑기
        while True:
            a = random.randint(0, 2047)
            b = random.randint(0, 2047)
            c = random.randint(0, 2047)
            d = random.randint(0, 2047)
            passphrase = str(a) + "-" + str(b) + "-" + str(c) + "-" + str(d)

            cursor.execute("SELECT order_id FROM Orders WHERE passphrase = ?", (passphrase,))
            if cursor.fetchone() == None:
                break

        # Orders 테이블에 저장 (0: 주문 대기)
        now_time = datetime.now().isoformat()
        cursor.execute(
            "INSERT INTO Orders (reservation_id, passphrase, total_price, order_status, created_at) VALUES (?, ?, ?, ?, ?)",
            (reservation_id, passphrase, total_price, 0, now_time)
        )
        order_id = cursor.lastrowid

        # OrderItems 테이블에 메뉴 하나씩 저장
        for menu_id in quantities:
            cursor.execute(
                "INSERT INTO OrderItems (order_id, menu_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                (order_id, menu_id, quantities[menu_id], prices[menu_id])
            )

        # 결제 정보 만들기
        deposit = None
        address = None
        amount_btc = None

        if method == 0:
            deposit = BANK_GUIDE
        else:
            idx = order_id % len(BITCOIN_ADDRESSES)
            address = BITCOIN_ADDRESSES[idx]
            amount_btc = f"{total_price / BTC_KRW_RATE:.8f}"

        # Payments 테이블에 저장 (0: 결제 대기)
        cursor.execute(
            "INSERT INTO Payments (order_id, payment_method, amount, payment_status, catch_deposit, catch_address, amount_btc) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (order_id, method, total_price, 0, deposit, address, amount_btc)
        )

        conn.commit()

    except Exception as e:
        conn.rollback()
        print("오류:", e)
        return {"ok": False, "message": "주문 저장 중 오류가 발생했습니다."}

    passphrase_dict = {"a": a, "b": b, "c": c, "d": d}

    # 실패 시연이면 바로 실패 처리 함수 호출
    if want_failed == True:
        UpdatePaymentStatus(conn, {"passphrase": passphrase_dict, "paymentStatus": 2})

    if method == 0:
        payment_info = {"id": 0, "catchDeposit": deposit, "amount": total_price}
    else:
        payment_info = {"id": 1, "catchAddress": address, "amountBTC": amount_btc}

    return {
        "ok": True,
        "data": {
            "passphrase": passphrase_dict,
            "totalPrice": total_price,
            "expiresAt": int(time.time()) + EXPIRE_SECONDS,
            "payment": payment_info
        }
    }


# 4. 결제 상태 관리
def UpdatePaymentStatus(conn, body):
    if type(body) != dict:
        return {"ok": False, "message": "요청 형식이 올바르지 않습니다."}

    # 니모닉 검사
    p = body.get("passphrase")
    if type(p) != dict:
        return {"ok": False, "message": "니모닉 형식이 올바르지 않습니다."}

    a = p.get("a")
    b = p.get("b")
    c = p.get("c")
    d = p.get("d")

    if type(a) != int or type(b) != int or type(c) != int or type(d) != int:
        return {"ok": False, "message": "니모닉 형식이 올바르지 않습니다."}
    if a < 0 or a > 2047 or b < 0 or b > 2047 or c < 0 or c > 2047 or d < 0 or d > 2047:
        return {"ok": False, "message": "니모닉 형식이 올바르지 않습니다."}

    passphrase = str(a) + "-" + str(b) + "-" + str(c) + "-" + str(d)

    result = body.get("paymentStatus")
    # 1: 성공, 2: 실패
    if result != 1 and result != 2:
        return {"ok": False, "message": "결제 결과는 1(성공) 또는 2(실패)여야 합니다."}

    cursor = conn.cursor()

    try:
        cursor.execute("SELECT order_id, reservation_id FROM Orders WHERE passphrase = ?", (passphrase,))
        order = cursor.fetchone()
        if order == None:
            return {"ok": False, "message": "일치하는 주문이 없습니다."}

        order_id = order[0]
        reservation_id = order[1]

        cursor.execute("SELECT payment_status FROM Payments WHERE order_id = ?", (order_id,))
        payment = cursor.fetchone()
        current_status = payment[0]

        if current_status != 0:
            if current_status == result:
                return {"ok": True, "data": {"message": "이미 처리된 결제입니다."}}
            else:
                return {"ok": False, "message": "이미 다른 결과로 처리된 결제입니다."}

        cursor.execute("UPDATE Payments SET payment_status = ? WHERE order_id = ?", (result, order_id))

        if result == 1:
            # 1: 주문 확인
            cursor.execute("UPDATE Orders SET order_status = 1 WHERE order_id = ?", (order_id,))
        else:
            # 3: 주문 취소
            cursor.execute("UPDATE Orders SET order_status = 3 WHERE order_id = ?", (order_id,))
            cursor.execute("UPDATE ReservationTargets SET remaining = remaining + 1 WHERE reservation_id = ?", (reservation_id,))

        conn.commit()

    except Exception as e:
        conn.rollback()
        print("오류:", e)
        return {"ok": False, "message": "결제 확인 중 오류가 발생했습니다. 다시 시도해 주세요."}

    return {"ok": True, "data": {"message": "결제 상태를 반영했습니다."}}


# 5. 주문 상태 제공
def CheckOrder(conn, body):
    if type(body) != dict:
        return {"ok": False, "message": "요청 형식이 올바르지 않습니다."}

    # 니모닉 검사 (위에서 쓴 코드 복사)
    p = body.get("passphrase")
    if type(p) != dict:
        return {"ok": False, "message": "니모닉 형식이 올바르지 않습니다."}

    a = p.get("a")
    b = p.get("b")
    c = p.get("c")
    d = p.get("d")

    if type(a) != int or type(b) != int or type(c) != int or type(d) != int:
        return {"ok": False, "message": "니모닉 형식이 올바르지 않습니다."}
    if a < 0 or a > 2047 or b < 0 or b > 2047 or c < 0 or c > 2047 or d < 0 or d > 2047:
        return {"ok": False, "message": "니모닉 형식이 올바르지 않습니다."}

    passphrase = str(a) + "-" + str(b) + "-" + str(c) + "-" + str(d)

    cursor = conn.cursor()
    cursor.execute(
        "SELECT o.order_status, o.total_price, "
        "p.payment_method, p.amount, p.payment_status, "
        "p.catch_deposit, p.catch_address, p.amount_btc, "
        "r.reservation_id, r.start_time, r.end_time, r.capacity, r.remaining "
        "FROM Orders o "
        "JOIN Payments p ON p.order_id = o.order_id "
        "JOIN ReservationTargets r ON r.reservation_id = o.reservation_id "
        "WHERE o.passphrase = ?",
        (passphrase,)
    )
    row = cursor.fetchone()

    if row == None:
        return {"ok": False, "message": "일치하는 주문이 없습니다."}

    if row[2] == 0:
        payment_info = {
            "id": 0,
            "catchDeposit": row[5],
            "amount": row[3],
            "status": row[4]
        }
    else:
        payment_info = {
            "id": 1,
            "catchAddress": row[6],
            "amountBTC": row[7],
            "status": row[4]
        }

    return {
        "ok": True,
        "data": {
            "status": row[0],
            "totalPrice": row[1],
            "reservation": {
                "id": row[8],
                "startTime": row[9],
                "endTime": row[10],
                "capacity": row[11],
                "remaining": row[12]
            },
            "payment": payment_info
        }
    }