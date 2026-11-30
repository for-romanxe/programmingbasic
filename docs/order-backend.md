# 주문 백엔드 로컬 실행

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app init-db
python app.py
```

서버 주소는 `http://127.0.0.1:5001`입니다. `GET /ping`은 `Pong`을 반환합니다.
기본 DB는 `instance/order-backend.sqlite3`이며, `CAFETERIA_DATABASE`로 경로를 바꿀 수 있습니다.
`init-db`로 테이블을 만든 다음 `Menus`와 `ReservationTargets`에 메뉴와 방문 시간 데이터를 입력합니다.

프론트엔드 실행 시 `VITE_DATA_SOURCE=server`를 설정하면 Vite가 아래 API 요청을 Flask 서버로 전달합니다.

| 메서드와 경로 | 역할 |
| --- | --- |
| `GET /api/menus` | 매장별 메뉴 목록 |
| `GET /api/reservations` | 방문 시간과 잔여 건수 |
| `POST /api/orders` | 주문 접수 및 니모닉 발급 |
| `POST /api/orders/check` | 니모닉으로 주문 조회 |

오류 응답은 `{"ok": false, "error": "..."}` 형식입니다. 접수 성공은 201, 마감은 409,
`wantFailed: true`로 요청한 결제 실패 시연은 422를 반환합니다.
실패 시연은 주문을 저장하기 전에 거절합니다. 이미 접수된 주문에 대해 내부 함수
`UpdatePaymentStatus`가 실패를 기록하면 주문·결제 상태를 2로 저장하고 잔여 건수를 한 번 복구합니다.

입금 안내는 시연용입니다. 결제 상태 갱신은 서버 내부에서 호출합니다.

```sh
python -m unittest -v
```
