import os
import sqlite3
from pathlib import Path

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

from OrderBackend import CheckOrder, MakeOrder, ReadAllMenus, ReadAllReservationTargets, get_connection


def create_app(config=None):
    app = Flask(__name__, static_folder=None)
    app.config.from_mapping(
        DATABASE=os.environ.get(
            "CAFETERIA_DATABASE", str(Path(app.instance_path) / "order-backend.sqlite3")
        ),
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if config is not None:
        app.config.update(config)

    def db():
        if "db" not in g:
            g.db = get_connection(app.config["DATABASE"])
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    @app.cli.command("init-db")
    def init_db():
        Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        db().executescript(schema)

    def respond(result, success_status=200):
        if result["ok"]:
            return jsonify(result), success_status
        return jsonify(ok=False, error=result["error"]), result["http_status"]

    @app.get("/ping")
    def ping():
        return "Pong"

    @app.get("/api/menus")
    def menus():
        return respond(ReadAllMenus(db()))

    @app.get("/api/reservations")
    def reservations():
        return respond(ReadAllReservationTargets(db()))

    @app.post("/api/orders")
    def order():
        return respond(MakeOrder(db(), request.get_json()), 201)

    @app.post("/api/orders/check")
    def check_order():
        return respond(CheckOrder(db(), request.get_json()))

    @app.errorhandler(sqlite3.Error)
    def database_error(error):
        app.logger.exception("DB 조회 실패")
        return jsonify(ok=False, error="DB 조회 중 오류가 발생했습니다."), 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(ok=False, error=error.description), error.code

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5001)
