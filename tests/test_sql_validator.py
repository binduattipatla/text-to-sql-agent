"""Tests for the SQLGlot-based SQL guardrails. Pure logic, no database needed."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import sqlglot

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.guardrails.sql_validator import get_referenced_tables, validate_sql  # noqa: E402

KNOWN_TABLES = {"customers", "products", "orders", "order_items", "payments"}


def get_limit(sql: str) -> int | None:
    limit_node = sqlglot.parse_one(sql, read="sqlite").args.get("limit")
    return int(limit_node.expression.this) if limit_node else None


def test_simple_select_is_valid_and_gets_default_limit() -> None:
    result = validate_sql("SELECT name FROM customers", KNOWN_TABLES, max_rows=50)

    assert result.is_valid
    assert result.errors == []
    assert result.referenced_tables == ["customers"]
    assert get_limit(result.safe_sql) == 50


def test_join_with_aggregation_is_valid() -> None:
    sql = """
        SELECT c.state, SUM(o.total_amount) AS total
        FROM customers c JOIN orders o ON o.customer_id = c.customer_id
        WHERE o.status = 'completed'
        GROUP BY c.state ORDER BY total DESC
    """
    result = validate_sql(sql, KNOWN_TABLES)

    assert result.is_valid
    assert result.referenced_tables == ["customers", "orders"]


def test_small_limit_is_preserved() -> None:
    result = validate_sql("SELECT * FROM orders LIMIT 5", KNOWN_TABLES, max_rows=100)

    assert result.is_valid
    assert get_limit(result.safe_sql) == 5


def test_large_limit_is_capped() -> None:
    result = validate_sql("SELECT * FROM orders LIMIT 100000", KNOWN_TABLES, max_rows=100)

    assert result.is_valid
    assert get_limit(result.safe_sql) == 100


def test_cte_names_are_not_treated_as_tables() -> None:
    sql = """
        WITH order_counts AS (
            SELECT customer_id, COUNT(*) AS n FROM orders GROUP BY customer_id
        )
        SELECT c.name, oc.n FROM order_counts oc
        JOIN customers c ON c.customer_id = oc.customer_id
    """
    result = validate_sql(sql, KNOWN_TABLES)

    assert result.is_valid
    assert result.referenced_tables == ["customers", "orders"]


def test_union_is_valid() -> None:
    sql = "SELECT city FROM customers UNION SELECT category FROM products"
    assert validate_sql(sql, KNOWN_TABLES).is_valid


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM customers",
        "UPDATE orders SET status = 'completed'",
        "INSERT INTO products (product_name) VALUES ('x')",
        "DROP TABLE customers",
        "CREATE TABLE evil (id INTEGER)",
        "ALTER TABLE customers ADD COLUMN x TEXT",
        "PRAGMA table_info(customers)",
        "ATTACH DATABASE 'other.db' AS other",
        "VACUUM",
        "REPLACE INTO products VALUES (1, 'x', 'y', 1.0)",
        "BEGIN TRANSACTION",
    ],
)
def test_non_select_statements_are_rejected(sql: str) -> None:
    result = validate_sql(sql, KNOWN_TABLES)

    assert not result.is_valid
    assert result.safe_sql is None
    assert result.errors


def test_stacked_statements_are_rejected() -> None:
    result = validate_sql("SELECT * FROM customers; DROP TABLE customers", KNOWN_TABLES)

    assert not result.is_valid
    assert "single SQL statement" in result.errors[0]


def test_unknown_table_is_rejected_with_helpful_message() -> None:
    result = validate_sql("SELECT * FROM employees", KNOWN_TABLES)

    assert not result.is_valid
    assert "Unknown table 'employees'" in result.errors[0]
    assert "customers" in result.errors[0]


def test_denied_function_is_rejected() -> None:
    result = validate_sql("SELECT load_extension('evil.so')", KNOWN_TABLES)

    assert not result.is_valid
    assert any("load_extension" in error for error in result.errors)


@pytest.mark.parametrize("sql", ["", "   ", ";"])
def test_empty_sql_is_rejected(sql: str) -> None:
    assert not validate_sql(sql, KNOWN_TABLES).is_valid


def test_unparseable_sql_is_rejected() -> None:
    result = validate_sql("SELEC name FROMM customers WHERE", KNOWN_TABLES)

    assert not result.is_valid
    assert result.errors


def test_get_referenced_tables_from_subquery() -> None:
    statement = sqlglot.parse_one(
        "SELECT * FROM customers WHERE customer_id IN (SELECT customer_id FROM orders)",
        read="sqlite",
    )
    assert get_referenced_tables(statement) == ["customers", "orders"]
