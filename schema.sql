CREATE TABLE IF NOT EXISTS Menus (
    menu_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    section_name TEXT NOT NULL CHECK(section_name IN ('만권화밥', '숑숑돈까스', '위델가')),
    price INTEGER NOT NULL CHECK(typeof(price) = 'integer' AND price > 0),
    image_path TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ReservationTargets (
    reservation_id INTEGER PRIMARY KEY,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK(typeof(capacity) = 'integer' AND capacity > 0),
    remaining INTEGER NOT NULL CHECK(typeof(remaining) = 'integer' AND remaining BETWEEN 0 AND capacity)
);

CREATE TABLE IF NOT EXISTS Orders (
    order_id INTEGER PRIMARY KEY,
    reservation_id INTEGER NOT NULL REFERENCES ReservationTargets(reservation_id),
    passphrase TEXT NOT NULL UNIQUE,
    total_price INTEGER NOT NULL CHECK(typeof(total_price) = 'integer' AND total_price > 0),
    order_status INTEGER NOT NULL CHECK(order_status IN (0, 1, 2)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS OrderItems (
    order_id INTEGER NOT NULL REFERENCES Orders(order_id),
    menu_id INTEGER NOT NULL REFERENCES Menus(menu_id),
    quantity INTEGER NOT NULL CHECK(typeof(quantity) = 'integer' AND quantity > 0),
    unit_price INTEGER NOT NULL CHECK(typeof(unit_price) = 'integer' AND unit_price > 0),
    PRIMARY KEY(order_id, menu_id)
);

CREATE TABLE IF NOT EXISTS Payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL UNIQUE REFERENCES Orders(order_id),
    payment_method INTEGER NOT NULL CHECK(payment_method IN (0, 1)),
    amount INTEGER NOT NULL CHECK(typeof(amount) = 'integer' AND amount > 0),
    payment_status INTEGER NOT NULL CHECK(payment_status IN (0, 1, 2)),
    catch_deposit TEXT,
    catch_address TEXT,
    amount_btc TEXT,
    CHECK((payment_method = 0 AND catch_deposit IS NOT NULL AND catch_address IS NULL AND amount_btc IS NULL)
       OR (payment_method = 1 AND catch_deposit IS NULL AND catch_address IS NOT NULL AND amount_btc IS NOT NULL))
);
