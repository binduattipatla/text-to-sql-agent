"""Tests for the ADK-facing schema tool. No live LLM calls are made here.

`inspect_database_schema` takes no arguments by design - the engine is
resolved internally from DATABASE_URL. To keep the test hermetic, each test
points DATABASE_URL at a fresh temp SQLite file and seeds it before calling
the tool, matching exactly what the tool will see when invoked for real.
"""

from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data.seed_database import create_and_seed_database  # noqa: E402
from src.database.connection import get_engine  # noqa: E402
from src.tools.schema_tool import inspect_database_schema  # noqa: E402

EXPECTED_TABLES = {"customers", "products", "orders", "order_items", "payments"}


@pytest.fixture()
def seeded_test_database(tmp_path, monkeypatch) -> None:
    """Seed a temp SQLite database and point DATABASE_URL at it."""
    db_path = tmp_path / "phase2_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    create_and_seed_database(get_engine())


def test_inspect_database_schema_returns_all_tables(seeded_test_database) -> None:
    result = inspect_database_schema()

    assert result["status"] == "success"
    assert set(result["tables"].keys()) == EXPECTED_TABLES


def test_inspect_database_schema_is_json_serializable(seeded_test_database) -> None:
    result = inspect_database_schema()

    json.dumps(result)  # raises TypeError if anything isn't serializable


def test_inspect_database_schema_exposes_pk_and_fk(seeded_test_database) -> None:
    result = inspect_database_schema()

    orders = result["tables"]["orders"]
    assert orders["primary_key"] == ["order_id"]
    assert any(
        fk["column"] == "customer_id" and fk["references_table"] == "customers"
        for fk in orders["foreign_keys"]
    )


def test_inspect_database_schema_takes_no_arguments() -> None:
    signature = inspect.signature(inspect_database_schema)
    assert len(signature.parameters) == 0
