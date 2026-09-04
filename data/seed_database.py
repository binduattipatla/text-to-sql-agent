"""Create and seed a deterministic e-commerce SQLite database.

Defines the schema (customers, products, orders, order_items, payments) with
SQLAlchemy Core and inserts a fixed set of sample rows, so the dataset is
identical on every run and test suites can rely on it.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from sqlalchemy import Column, Date, ForeignKey, Integer, MetaData, Numeric, String, Table
from sqlalchemy.engine import Engine

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database.connection import get_engine  # noqa: E402

metadata = MetaData()

customers = Table(
    "customers",
    metadata,
    Column("customer_id", Integer, primary_key=True),
    Column("name", String, nullable=False),
    Column("email", String, nullable=False, unique=True),
    Column("city", String, nullable=False),
    Column("state", String, nullable=False),
    Column("signup_date", Date, nullable=False),
)

products = Table(
    "products",
    metadata,
    Column("product_id", Integer, primary_key=True),
    Column("product_name", String, nullable=False),
    Column("category", String, nullable=False),
    Column("price", Numeric(10, 2), nullable=False),
)

orders = Table(
    "orders",
    metadata,
    Column("order_id", Integer, primary_key=True),
    Column("customer_id", Integer, ForeignKey("customers.customer_id"), nullable=False),
    Column("order_date", Date, nullable=False),
    Column("status", String, nullable=False),
    Column("total_amount", Numeric(10, 2), nullable=False),
)

order_items = Table(
    "order_items",
    metadata,
    Column("order_item_id", Integer, primary_key=True),
    Column("order_id", Integer, ForeignKey("orders.order_id"), nullable=False),
    Column("product_id", Integer, ForeignKey("products.product_id"), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("unit_price", Numeric(10, 2), nullable=False),
)

payments = Table(
    "payments",
    metadata,
    Column("payment_id", Integer, primary_key=True),
    Column("order_id", Integer, ForeignKey("orders.order_id"), nullable=False),
    Column("payment_method", String, nullable=False),
    Column("amount", Numeric(10, 2), nullable=False),
    Column("payment_date", Date, nullable=False),
    Column("payment_status", String, nullable=False),
)


CUSTOMERS_DATA = [
    {"customer_id": 1, "name": "Alice Johnson", "email": "alice.johnson@example.com", "city": "San Francisco", "state": "CA", "signup_date": date(2023, 1, 15)},
    {"customer_id": 2, "name": "Bob Smith", "email": "bob.smith@example.com", "city": "Austin", "state": "TX", "signup_date": date(2023, 2, 20)},
    {"customer_id": 3, "name": "Carol Davis", "email": "carol.davis@example.com", "city": "New York", "state": "NY", "signup_date": date(2023, 3, 5)},
    {"customer_id": 4, "name": "David Wilson", "email": "david.wilson@example.com", "city": "Seattle", "state": "WA", "signup_date": date(2023, 3, 22)},
    {"customer_id": 5, "name": "Emma Brown", "email": "emma.brown@example.com", "city": "Chicago", "state": "IL", "signup_date": date(2023, 4, 10)},
    {"customer_id": 6, "name": "Frank Miller", "email": "frank.miller@example.com", "city": "Denver", "state": "CO", "signup_date": date(2023, 5, 1)},
    {"customer_id": 7, "name": "Grace Lee", "email": "grace.lee@example.com", "city": "Boston", "state": "MA", "signup_date": date(2023, 5, 18)},
    {"customer_id": 8, "name": "Henry Clark", "email": "henry.clark@example.com", "city": "Miami", "state": "FL", "signup_date": date(2023, 6, 2)},
    {"customer_id": 9, "name": "Ivy Martinez", "email": "ivy.martinez@example.com", "city": "San Francisco", "state": "CA", "signup_date": date(2023, 6, 25)},
    {"customer_id": 10, "name": "Jack Taylor", "email": "jack.taylor@example.com", "city": "Austin", "state": "TX", "signup_date": date(2023, 7, 14)},
    {"customer_id": 11, "name": "Karen White", "email": "karen.white@example.com", "city": "New York", "state": "NY", "signup_date": date(2023, 8, 1)},
    {"customer_id": 12, "name": "Leo Harris", "email": "leo.harris@example.com", "city": "Seattle", "state": "WA", "signup_date": date(2023, 8, 19)},
    # No orders on purpose, to exercise customers with zero orders.
    {"customer_id": 13, "name": "Mia Thompson", "email": "mia.thompson@example.com", "city": "Chicago", "state": "IL", "signup_date": date(2023, 9, 3)},
    {"customer_id": 14, "name": "Noah Garcia", "email": "noah.garcia@example.com", "city": "Denver", "state": "CO", "signup_date": date(2023, 9, 27)},
    {"customer_id": 15, "name": "Olivia Robinson", "email": "olivia.robinson@example.com", "city": "Boston", "state": "MA", "signup_date": date(2023, 10, 12)},
]

PRODUCTS_DATA = [
    {"product_id": 1, "product_name": "Wireless Mouse", "category": "Electronics", "price": 24.99},
    {"product_id": 2, "product_name": "Mechanical Keyboard", "category": "Electronics", "price": 79.99},
    {"product_id": 3, "product_name": "USB-C Charger", "category": "Electronics", "price": 19.99},
    {"product_id": 4, "product_name": "The Pragmatic Programmer", "category": "Books", "price": 34.99},
    {"product_id": 5, "product_name": "Clean Code", "category": "Books", "price": 29.99},
    {"product_id": 6, "product_name": "Cotton T-Shirt", "category": "Clothing", "price": 14.99},
    {"product_id": 7, "product_name": "Denim Jeans", "category": "Clothing", "price": 49.99},
    {"product_id": 8, "product_name": "Winter Jacket", "category": "Clothing", "price": 89.99},
    {"product_id": 9, "product_name": "Ceramic Mug Set", "category": "Home", "price": 22.50},
    {"product_id": 10, "product_name": "Table Lamp", "category": "Home", "price": 39.95},
    {"product_id": 11, "product_name": "Yoga Mat", "category": "Sports", "price": 27.00},
    {"product_id": 12, "product_name": "Running Shoes", "category": "Sports", "price": 74.50},
]

# status + total_amount below are derived from ORDER_ITEMS_DATA further down,
# and kept in sync by hand since this dataset is static and deterministic.
ORDERS_DATA = [
    {"order_id": 1, "customer_id": 1, "order_date": date(2023, 2, 1), "status": "completed", "total_amount": 69.97},
    {"order_id": 2, "customer_id": 1, "order_date": date(2023, 4, 15), "status": "completed", "total_amount": 34.99},
    {"order_id": 3, "customer_id": 2, "order_date": date(2023, 3, 1), "status": "completed", "total_amount": 79.99},
    {"order_id": 4, "customer_id": 2, "order_date": date(2023, 6, 10), "status": "cancelled", "total_amount": 44.97},
    {"order_id": 5, "customer_id": 3, "order_date": date(2023, 3, 20), "status": "completed", "total_amount": 79.97},
    {"order_id": 6, "customer_id": 3, "order_date": date(2023, 7, 5), "status": "pending", "total_amount": 22.50},
    {"order_id": 7, "customer_id": 4, "order_date": date(2023, 4, 1), "status": "completed", "total_amount": 101.50},
    {"order_id": 8, "customer_id": 5, "order_date": date(2023, 5, 1), "status": "completed", "total_amount": 59.98},
    {"order_id": 9, "customer_id": 5, "order_date": date(2023, 8, 1), "status": "completed", "total_amount": 62.45},
    {"order_id": 10, "customer_id": 6, "order_date": date(2023, 5, 15), "status": "cancelled", "total_amount": 89.99},
    {"order_id": 11, "customer_id": 7, "order_date": date(2023, 6, 1), "status": "completed", "total_amount": 39.98},
    {"order_id": 12, "customer_id": 8, "order_date": date(2023, 6, 20), "status": "completed", "total_amount": 104.98},
    {"order_id": 13, "customer_id": 8, "order_date": date(2023, 9, 1), "status": "pending", "total_amount": 34.99},
    {"order_id": 14, "customer_id": 9, "order_date": date(2023, 7, 1), "status": "completed", "total_amount": 149.00},
    {"order_id": 15, "customer_id": 9, "order_date": date(2023, 9, 15), "status": "completed", "total_amount": 64.98},
    {"order_id": 16, "customer_id": 9, "order_date": date(2023, 10, 1), "status": "cancelled", "total_amount": 45.00},
    {"order_id": 17, "customer_id": 10, "order_date": date(2023, 7, 20), "status": "completed", "total_amount": 81.00},
    {"order_id": 18, "customer_id": 10, "order_date": date(2023, 10, 5), "status": "pending", "total_amount": 39.95},
    {"order_id": 19, "customer_id": 11, "order_date": date(2023, 8, 10), "status": "completed", "total_amount": 64.98},
    {"order_id": 20, "customer_id": 12, "order_date": date(2023, 8, 25), "status": "completed", "total_amount": 79.99},
    {"order_id": 21, "customer_id": 1, "order_date": date(2023, 11, 1), "status": "pending", "total_amount": 44.98},
    {"order_id": 22, "customer_id": 4, "order_date": date(2023, 11, 10), "status": "completed", "total_amount": 89.99},
]

ORDER_ITEMS_DATA = [
    {"order_item_id": 1, "order_id": 1, "product_id": 1, "quantity": 2, "unit_price": 24.99},
    {"order_item_id": 2, "order_id": 1, "product_id": 3, "quantity": 1, "unit_price": 19.99},
    {"order_item_id": 3, "order_id": 2, "product_id": 4, "quantity": 1, "unit_price": 34.99},
    {"order_item_id": 4, "order_id": 3, "product_id": 2, "quantity": 1, "unit_price": 79.99},
    {"order_item_id": 5, "order_id": 4, "product_id": 6, "quantity": 3, "unit_price": 14.99},
    {"order_item_id": 6, "order_id": 5, "product_id": 7, "quantity": 1, "unit_price": 49.99},
    {"order_item_id": 7, "order_id": 5, "product_id": 6, "quantity": 2, "unit_price": 14.99},
    {"order_item_id": 8, "order_id": 6, "product_id": 9, "quantity": 1, "unit_price": 22.50},
    {"order_item_id": 9, "order_id": 7, "product_id": 11, "quantity": 1, "unit_price": 27.00},
    {"order_item_id": 10, "order_id": 7, "product_id": 12, "quantity": 1, "unit_price": 74.50},
    {"order_item_id": 11, "order_id": 8, "product_id": 5, "quantity": 2, "unit_price": 29.99},
    {"order_item_id": 12, "order_id": 9, "product_id": 10, "quantity": 1, "unit_price": 39.95},
    {"order_item_id": 13, "order_id": 9, "product_id": 9, "quantity": 1, "unit_price": 22.50},
    {"order_item_id": 14, "order_id": 10, "product_id": 8, "quantity": 1, "unit_price": 89.99},
    {"order_item_id": 15, "order_id": 11, "product_id": 3, "quantity": 2, "unit_price": 19.99},
    {"order_item_id": 16, "order_id": 12, "product_id": 1, "quantity": 1, "unit_price": 24.99},
    {"order_item_id": 17, "order_id": 12, "product_id": 2, "quantity": 1, "unit_price": 79.99},
    {"order_item_id": 18, "order_id": 13, "product_id": 4, "quantity": 1, "unit_price": 34.99},
    {"order_item_id": 19, "order_id": 14, "product_id": 12, "quantity": 2, "unit_price": 74.50},
    {"order_item_id": 20, "order_id": 15, "product_id": 6, "quantity": 1, "unit_price": 14.99},
    {"order_item_id": 21, "order_id": 15, "product_id": 7, "quantity": 1, "unit_price": 49.99},
    {"order_item_id": 22, "order_id": 16, "product_id": 9, "quantity": 2, "unit_price": 22.50},
    {"order_item_id": 23, "order_id": 17, "product_id": 11, "quantity": 3, "unit_price": 27.00},
    {"order_item_id": 24, "order_id": 18, "product_id": 10, "quantity": 1, "unit_price": 39.95},
    {"order_item_id": 25, "order_id": 19, "product_id": 5, "quantity": 1, "unit_price": 29.99},
    {"order_item_id": 26, "order_id": 19, "product_id": 4, "quantity": 1, "unit_price": 34.99},
    {"order_item_id": 27, "order_id": 20, "product_id": 2, "quantity": 1, "unit_price": 79.99},
    {"order_item_id": 28, "order_id": 21, "product_id": 1, "quantity": 1, "unit_price": 24.99},
    {"order_item_id": 29, "order_id": 21, "product_id": 3, "quantity": 1, "unit_price": 19.99},
    {"order_item_id": 30, "order_id": 22, "product_id": 8, "quantity": 1, "unit_price": 89.99},
]

_PAYMENT_METHODS = ["credit_card", "paypal", "debit_card", "gift_card"]
_STATUS_TO_PAYMENT_STATUS = {"completed": "paid", "cancelled": "refunded", "pending": "pending"}

PAYMENTS_DATA = [
    {
        "payment_id": order["order_id"],
        "order_id": order["order_id"],
        "payment_method": _PAYMENT_METHODS[order["order_id"] % len(_PAYMENT_METHODS)],
        "amount": order["total_amount"],
        "payment_date": order["order_date"],
        "payment_status": _STATUS_TO_PAYMENT_STATUS[order["status"]],
    }
    for order in ORDERS_DATA
]


def create_and_seed_database(engine: Engine) -> None:
    """Create all tables (dropping any existing ones) and insert sample data."""
    metadata.drop_all(engine)
    metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(customers.insert(), CUSTOMERS_DATA)
        conn.execute(products.insert(), PRODUCTS_DATA)
        conn.execute(orders.insert(), ORDERS_DATA)
        conn.execute(order_items.insert(), ORDER_ITEMS_DATA)
        conn.execute(payments.insert(), PAYMENTS_DATA)


def main() -> None:
    """Seed the configured database and print a summary."""
    engine = get_engine()
    create_and_seed_database(engine)

    print(f"Seeded database at {engine.url}")
    print(f"  customers:   {len(CUSTOMERS_DATA)}")
    print(f"  products:    {len(PRODUCTS_DATA)}")
    print(f"  orders:      {len(ORDERS_DATA)}")
    print(f"  order_items: {len(ORDER_ITEMS_DATA)}")
    print(f"  payments:    {len(PAYMENTS_DATA)}")


if __name__ == "__main__":
    main()
