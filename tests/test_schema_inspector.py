"""Tests for the dynamic database schema inspector.

Seeds an in-memory SQLite database with the same deterministic dataset used
elsewhere, then verifies the inspector reports the expected tables, primary
keys, foreign key relationships, and column metadata.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data.seed_database import create_and_seed_database  # noqa: E402
from src.database.schema_inspector import get_database_schema, get_table_names  # noqa: E402

EXPECTED_TABLES = {"customers", "products", "orders", "order_items", "payments"}


@pytest.fixture()
def engine() -> Engine:
    """In-memory SQLite engine seeded with the deterministic sample dataset."""
    test_engine = create_engine("sqlite:///:memory:")
    create_and_seed_database(test_engine)
    return test_engine


def test_expected_tables_exist(engine: Engine) -> None:
    assert set(get_table_names(engine)) == EXPECTED_TABLES


def test_orders_customer_id_references_customers(engine: Engine) -> None:
    schema = get_database_schema(engine)
    foreign_keys = schema.tables["orders"].foreign_keys

    assert any(
        fk.column == "customer_id"
        and fk.references_table == "customers"
        and fk.references_column == "customer_id"
        for fk in foreign_keys
    )


def test_order_items_order_id_references_orders(engine: Engine) -> None:
    schema = get_database_schema(engine)
    foreign_keys = schema.tables["order_items"].foreign_keys

    assert any(
        fk.column == "order_id"
        and fk.references_table == "orders"
        and fk.references_column == "order_id"
        for fk in foreign_keys
    )


def test_order_items_product_id_references_products(engine: Engine) -> None:
    schema = get_database_schema(engine)
    foreign_keys = schema.tables["order_items"].foreign_keys

    assert any(
        fk.column == "product_id"
        and fk.references_table == "products"
        and fk.references_column == "product_id"
        for fk in foreign_keys
    )


def test_payments_order_id_references_orders(engine: Engine) -> None:
    schema = get_database_schema(engine)
    foreign_keys = schema.tables["payments"].foreign_keys

    assert any(
        fk.column == "order_id"
        and fk.references_table == "orders"
        and fk.references_column == "order_id"
        for fk in foreign_keys
    )


def test_primary_keys_detected(engine: Engine) -> None:
    schema = get_database_schema(engine)

    assert schema.tables["customers"].primary_key == ["customer_id"]
    assert schema.tables["products"].primary_key == ["product_id"]
    assert schema.tables["orders"].primary_key == ["order_id"]
    assert schema.tables["order_items"].primary_key == ["order_item_id"]
    assert schema.tables["payments"].primary_key == ["payment_id"]


def test_column_metadata_returned_correctly(engine: Engine) -> None:
    schema = get_database_schema(engine)
    columns = {column.name: column for column in schema.tables["customers"].columns}

    expected_columns = {"customer_id", "name", "email", "city", "state", "signup_date"}
    assert set(columns) == expected_columns

    assert columns["customer_id"].primary_key is True
    assert columns["customer_id"].nullable is False
    assert columns["name"].primary_key is False
    assert columns["name"].nullable is False
