from __future__ import annotations

import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "shoe_store.db"


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database() -> None:
    with connect() as connection:
        connection.executescript((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))
        if connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            return
        seed = json.loads((BASE_DIR / "seed.json").read_text(encoding="utf-8"))
        connection.executemany("INSERT INTO roles(id, name) VALUES (?, ?)", seed["roles"])
        connection.executemany(
            "INSERT INTO users(role_id, full_name, login, password) VALUES (?, ?, ?, ?)",
            seed["users"],
        )
        for table, key in (
            ("categories", "categories"),
            ("manufacturers", "manufacturers"),
            ("suppliers", "suppliers"),
        ):
            connection.executemany(
                f"INSERT INTO {table}(name) VALUES (?)",
                [(value,) for value in seed[key]],
            )
        lookup = {}
        for table in ("categories", "manufacturers", "suppliers"):
            lookup[table] = {
                row["name"]: row["id"]
                for row in connection.execute(f"SELECT id, name FROM {table}")
            }
        connection.executemany(
            """
            INSERT INTO products(
                article, name, unit, price, supplier_id, manufacturer_id,
                category_id, discount, stock, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    p["article"],
                    p["name"],
                    p["unit"],
                    p["price"],
                    lookup["suppliers"][p["supplier"]],
                    lookup["manufacturers"][p["manufacturer"]],
                    lookup["categories"][p["category"]],
                    p["discount"],
                    p["stock"],
                    p["description"],
                )
                for p in seed["products"]
            ],
        )
        connection.executemany(
            "INSERT INTO pickup_points(address) VALUES (?)",
            [(address,) for address in seed["pickup_points"]],
        )


def authenticate(login: str, password: str):
    with connect() as connection:
        return connection.execute(
            """
            SELECT users.id, users.full_name, roles.name AS role
            FROM users JOIN roles ON roles.id = users.role_id
            WHERE users.login = ? AND users.password = ?
            """,
            (login.strip(), password),
        ).fetchone()


def products(search: str = "", supplier: str = "", sort_mode: str = ""):
    clauses = []
    params = []
    if supplier and supplier != "Все поставщики":
        clauses.append("s.name = ?")
        params.append(supplier)
    words = [word.casefold() for word in search.split() if word.strip()]
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    order = {
        "Остаток по возрастанию": "p.stock ASC",
        "Остаток по убыванию": "p.stock DESC",
    }.get(sort_mode, "p.id ASC")
    with connect() as connection:
        rows = connection.execute(
            f"""
            SELECT p.*, c.name AS category, m.name AS manufacturer, s.name AS supplier
            FROM products p
            JOIN categories c ON c.id = p.category_id
            JOIN manufacturers m ON m.id = p.manufacturer_id
            JOIN suppliers s ON s.id = p.supplier_id
            {where} ORDER BY {order}
            """,
            params,
        ).fetchall()
    if not words:
        return rows
    return [
        row
        for row in rows
        if all(
            word in " ".join(str(value) for value in row).casefold()
            for word in words
        )
    ]


def reference_values(table: str):
    allowed = {"categories", "manufacturers", "suppliers", "pickup_points"}
    if table not in allowed:
        raise ValueError("Недопустимый справочник")
    field = "address" if table == "pickup_points" else "name"
    with connect() as connection:
        return [row[field] for row in connection.execute(f"SELECT {field} FROM {table}")]


def save_product(data: dict, product_id: int | None = None) -> None:
    if data["price"] < 0 or data["stock"] < 0:
        raise ValueError("Цена и остаток не могут быть отрицательными.")
    if not 0 <= data["discount"] <= 100:
        raise ValueError("Скидка должна быть от 0 до 100.")
    with connect() as connection:
        ids = {}
        for table, key in (
            ("categories", "category"),
            ("manufacturers", "manufacturer"),
            ("suppliers", "supplier"),
        ):
            connection.execute(f"INSERT OR IGNORE INTO {table}(name) VALUES (?)", (data[key],))
            ids[key] = connection.execute(
                f"SELECT id FROM {table} WHERE name = ?", (data[key],)
            ).fetchone()["id"]
        values = (
            data["article"],
            data["name"],
            data["unit"],
            data["price"],
            ids["supplier"],
            ids["manufacturer"],
            ids["category"],
            data["discount"],
            data["stock"],
            data["description"],
        )
        if product_id:
            connection.execute(
                """
                UPDATE products SET article=?, name=?, unit=?, price=?, supplier_id=?,
                    manufacturer_id=?, category_id=?, discount=?, stock=?,
                    description=? WHERE id=?
                """,
                values + (product_id,),
            )
        else:
            connection.execute(
                """
                INSERT INTO products(
                    article, name, unit, price, supplier_id, manufacturer_id,
                    category_id, discount, stock, description
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )


def delete_product(product_id: int) -> None:
    with connect() as connection:
        if connection.execute(
            "SELECT 1 FROM order_items WHERE product_id = ?", (product_id,)
        ).fetchone():
            raise ValueError("Товар присутствует в заказе и не может быть удалён.")
        connection.execute("DELETE FROM products WHERE id = ?", (product_id,))


def orders():
    with connect() as connection:
        return connection.execute(
            """
            SELECT o.*, pp.address,
                GROUP_CONCAT(p.article || ' × ' || oi.quantity, ', ') AS items
            FROM orders o
            JOIN pickup_points pp ON pp.id = o.pickup_point_id
            LEFT JOIN order_items oi ON oi.order_id = o.id
            LEFT JOIN products p ON p.id = oi.product_id
            GROUP BY o.id ORDER BY o.id
            """
        ).fetchall()


def order_by_id(order_id: int):
    with connect() as connection:
        return connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()


def order_items(order_id: int):
    with connect() as connection:
        return connection.execute(
            """
            SELECT p.article, p.name, oi.quantity
            FROM order_items oi JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id = ? ORDER BY p.article
            """,
            (order_id,),
        ).fetchall()


def save_order(data: dict, order_id: int | None = None) -> None:
    if not data["items"]:
        raise ValueError("Добавьте в заказ хотя бы один товар.")
    with connect() as connection:
        parsed_items = []
        for article, quantity in data["items"]:
            product = connection.execute(
                "SELECT id FROM products WHERE article = ?", (article,)
            ).fetchone()
            if not product:
                raise ValueError(f"Товар с артикулом {article} не найден.")
            quantity = int(quantity)
            if quantity <= 0:
                raise ValueError("Количество товара должно быть больше нуля.")
            parsed_items.append((product["id"], quantity))
        connection.execute(
            "INSERT OR IGNORE INTO pickup_points(address) VALUES (?)", (data["address"],)
        )
        point_id = connection.execute(
            "SELECT id FROM pickup_points WHERE address = ?", (data["address"],)
        ).fetchone()["id"]
        values = (
            data["order_date"], data["delivery_date"], point_id,
            data["customer_name"], data["receive_code"], data["status"],
        )
        if order_id:
            connection.execute(
                """
                UPDATE orders SET order_date=?, delivery_date=?, pickup_point_id=?,
                    customer_name=?, receive_code=?, status=? WHERE id=?
                """,
                values + (order_id,),
            )
            connection.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
        else:
            order_id = connection.execute(
                """
                INSERT INTO orders(order_date, delivery_date, pickup_point_id,
                    customer_name, receive_code, status) VALUES (?, ?, ?, ?, ?, ?)
                """,
                values,
            ).lastrowid
        connection.executemany(
            "INSERT INTO order_items(order_id, product_id, quantity) VALUES (?, ?, ?)",
            [(order_id, product_id, quantity) for product_id, quantity in parsed_items],
        )


def delete_order(order_id: int) -> None:
    with connect() as connection:
        connection.execute("DELETE FROM orders WHERE id = ?", (order_id,))
