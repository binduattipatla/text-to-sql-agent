"""Tests for the ADK-facing SQL validation and execution tools. No LLM calls."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data.seed_database import create_and_seed_database  # noqa: E402
from src.database.connection import get_engine  # noqa: E402
from src.tools.sql_tools import (  # noqa: E402
    MAX_EXECUTION_ATTEMPTS,
    execute_sql_query,
    validate_sql_query,
)


@pytest.fixture()
def seeded_test_database(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'tools_test.db'}")
    monkeypatch.setenv("SQL_MAX_ROWS", "10")
    create_and_seed_database(get_engine())


def make_tool_context(invocation_id: str = "inv-1") -> SimpleNamespace:
    """Minimal stand-in for ADK's ToolContext: the tools only use these two attributes."""
    return SimpleNamespace(state={}, invocation_id=invocation_id)


def test_validate_tool_accepts_select(seeded_test_database) -> None:
    result = validate_sql_query("SELECT name FROM customers")

    assert result["status"] == "success"
    assert "LIMIT 10" in result["safe_sql"]
    assert result["referenced_tables"] == ["customers"]


def test_validate_tool_rejects_write(seeded_test_database) -> None:
    result = validate_sql_query("DROP TABLE customers")

    assert result["status"] == "error"
    assert result["error_type"] == "validation"


def test_execute_tool_returns_rows(seeded_test_database) -> None:
    result = execute_sql_query(
        "SELECT payment_method, COUNT(*) AS n FROM payments GROUP BY payment_method",
        make_tool_context(),
    )

    assert result["status"] == "success"
    assert result["columns"] == ["payment_method", "n"]
    assert result["row_count"] > 0
    json.dumps(result)


def test_execute_tool_caps_rows(seeded_test_database) -> None:
    result = execute_sql_query("SELECT * FROM orders", make_tool_context())

    assert result["row_count"] == 10


def test_execute_tool_reports_database_errors(seeded_test_database) -> None:
    result = execute_sql_query("SELECT no_such_column FROM customers", make_tool_context())

    assert result["status"] == "error"
    assert result["error_type"] == "database"
    assert "no_such_column" in result["errors"][0]


def test_execute_tool_rejects_unsafe_sql(seeded_test_database) -> None:
    result = execute_sql_query("DELETE FROM customers", make_tool_context())

    assert result["status"] == "error"
    assert result["error_type"] == "validation"


def test_execute_tool_enforces_attempt_limit(seeded_test_database) -> None:
    tool_context = make_tool_context()
    for _ in range(MAX_EXECUTION_ATTEMPTS):
        assert execute_sql_query("SELECT 1", tool_context)["status"] == "success"

    result = execute_sql_query("SELECT 1", tool_context)

    assert result["status"] == "error"
    assert result["error_type"] == "attempt_limit"


def test_attempt_limit_resets_for_new_turn(seeded_test_database) -> None:
    tool_context = make_tool_context("turn-1")
    for _ in range(MAX_EXECUTION_ATTEMPTS + 1):
        execute_sql_query("SELECT 1", tool_context)

    tool_context.invocation_id = "turn-2"
    assert execute_sql_query("SELECT 1", tool_context)["status"] == "success"
