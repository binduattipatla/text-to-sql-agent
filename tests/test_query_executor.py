"""Tests for read-only query execution against a seeded temp SQLite database."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data.seed_database import create_and_seed_database  # noqa: E402
from src.database.connection import get_engine  # noqa: E402
from src.database.query_executor import execute_read_only_query  # noqa: E402


@pytest.fixture()
def seeded_engine(tmp_path):
    engine = get_engine(f"sqlite:///{tmp_path / 'executor_test.db'}")
    create_and_seed_database(engine)
    return engine


def test_returns_columns_and_rows(seeded_engine) -> None:
    result = execute_read_only_query(
        seeded_engine, "SELECT customer_id, name FROM customers ORDER BY customer_id", 100
    )

    assert result.columns == ["customer_id", "name"]
    assert result.row_count == 15
    assert result.rows[0][0] == 1
    assert not result.truncated


def test_row_cap_sets_truncated_flag(seeded_engine) -> None:
    result = execute_read_only_query(seeded_engine, "SELECT * FROM orders", 5)

    assert result.row_count == 5
    assert result.truncated


def test_values_are_json_friendly(seeded_engine) -> None:
    result = execute_read_only_query(
        seeded_engine, "SELECT order_date, total_amount FROM orders LIMIT 1", 10
    )
    order_date, total_amount = result.rows[0]

    assert isinstance(order_date, str)
    assert isinstance(total_amount, (int, float))


def test_writes_are_blocked_even_without_guardrails(seeded_engine) -> None:
    with pytest.raises(OperationalError, match="readonly"):
        execute_read_only_query(seeded_engine, "DELETE FROM payments", 10)

    remaining = execute_read_only_query(seeded_engine, "SELECT COUNT(*) FROM payments", 10)
    assert remaining.rows[0][0] == 22


def test_connection_is_writable_again_after_query(seeded_engine) -> None:
    """query_only must not leak onto pooled connections used elsewhere."""
    execute_read_only_query(seeded_engine, "SELECT 1", 10)

    with seeded_engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE scratch (id INTEGER)")


def test_sql_errors_propagate(seeded_engine) -> None:
    with pytest.raises(OperationalError):
        execute_read_only_query(seeded_engine, "SELECT missing_column FROM customers", 10)
