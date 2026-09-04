"""Schema inspection exposed in a form suitable for registration as an ADK tool.

This module only shapes data for an LLM-facing tool; the actual ADK agent and
tool registration come in a later phase.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.engine import Engine

from src.database.connection import get_engine
from src.database.schema_inspector import get_database_schema


def get_schema_tool(engine: Engine) -> dict[str, Any]:
    """Return the database schema as an LLM-friendly nested dict.

    Shape:
        {
          "tables": {
            "<table_name>": {
              "columns": [{"name", "type", "nullable", "primary_key"}, ...],
              "primary_key": [...],
              "foreign_keys": [{"column", "references_table", "references_column"}, ...]
            }
          }
        }
    """
    schema = get_database_schema(engine)

    return {
        "tables": {
            name: {
                "columns": [column.model_dump() for column in table.columns],
                "primary_key": table.primary_key,
                "foreign_keys": [fk.model_dump() for fk in table.foreign_keys],
            }
            for name, table in schema.tables.items()
        }
    }


def inspect_database_schema() -> dict[str, Any]:
    """ADK tool: inspect the configured database and return its schema.

    Takes no arguments, so the LLM never has to supply a SQLAlchemy engine
    or connection details - those stay internal to the database layer. The
    engine is resolved from environment configuration on every call.

    Returns a JSON-serializable dict, either:
        {"status": "success", "tables": {...}}
        {"status": "error", "error_message": "..."}
    """
    try:
        engine = get_engine()
        schema = get_schema_tool(engine)
    except Exception as exc:  # noqa: BLE001 - surfaced to the LLM as tool output
        return {"status": "error", "error_message": str(exc)}

    return {"status": "success", **schema}
