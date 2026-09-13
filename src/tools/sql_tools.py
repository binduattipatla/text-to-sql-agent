"""ADK tools for validating and executing SQL produced by the agent.

Both tools take only the SQL string from the LLM; the database engine and
the known table names are resolved internally, never supplied by the model.
Each tool returns a JSON-serializable dict with a `status` key so the agent
can read errors and correct its query.

`execute_sql_query` enforces a hard cap on how many queries the agent may
run per user turn, so a confused model cannot loop forever.
"""

from __future__ import annotations

import os
from typing import Any

from google.adk.tools import ToolContext
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from src.database.connection import get_engine
from src.database.query_executor import execute_read_only_query
from src.database.schema_inspector import get_table_names
from src.guardrails.sql_validator import DEFAULT_MAX_ROWS, validate_sql
from src.models.sql_models import QueryResult, SQLValidationResult

MAX_EXECUTION_ATTEMPTS = 3
ATTEMPT_COUNT_KEY = "sql_execution_attempts"
ATTEMPT_INVOCATION_KEY = "sql_execution_invocation_id"


def get_max_rows() -> int:
    """Return the configured result row cap (SQL_MAX_ROWS env var)."""
    return int(os.environ.get("SQL_MAX_ROWS", DEFAULT_MAX_ROWS))


def validate_against_database(engine: Engine, sql: str) -> SQLValidationResult:
    """Validate SQL using the live database's table names."""
    known_tables = set(get_table_names(engine))
    return validate_sql(sql, known_tables, max_rows=get_max_rows())


def run_validated_query(engine: Engine, sql: str) -> tuple[SQLValidationResult, QueryResult | None]:
    """Validate SQL and, only if it passes, execute the guarded version."""
    validation = validate_against_database(engine, sql)
    if not validation.is_valid or validation.safe_sql is None:
        return validation, None
    return validation, execute_read_only_query(engine, validation.safe_sql, get_max_rows())


def register_execution_attempt(tool_context: ToolContext) -> int:
    """Increment and return the execution attempt count for the current turn."""
    state = tool_context.state
    invocation_id = tool_context.invocation_id
    if state.get(ATTEMPT_INVOCATION_KEY) != invocation_id:
        state[ATTEMPT_INVOCATION_KEY] = invocation_id
        state[ATTEMPT_COUNT_KEY] = 0
    attempt_count = int(state.get(ATTEMPT_COUNT_KEY, 0)) + 1
    state[ATTEMPT_COUNT_KEY] = attempt_count
    return attempt_count


def validation_error_response(validation: SQLValidationResult) -> dict[str, Any]:
    """Shape a rejected validation for the LLM."""
    return {
        "status": "error",
        "error_type": "validation",
        "errors": validation.errors,
        "submitted_sql": validation.original_sql,
    }


def validate_sql_query(sql: str) -> dict[str, Any]:
    """ADK tool: check a SQL query against the safety guardrails without running it.

    Args:
        sql: A single SQLite SELECT query.

    Returns:
        {"status": "success", "safe_sql": "...", "referenced_tables": [...]}
        or {"status": "error", "error_type": "validation", "errors": [...]}.
    """
    try:
        validation = validate_against_database(get_engine(), sql)
    except SQLAlchemyError as exc:
        return {"status": "error", "error_type": "database", "errors": [str(exc)]}

    if not validation.is_valid:
        return validation_error_response(validation)
    return {
        "status": "success",
        "safe_sql": validation.safe_sql,
        "referenced_tables": validation.referenced_tables,
    }


def execute_sql_query(sql: str, tool_context: ToolContext) -> dict[str, Any]:
    """ADK tool: validate and execute a read-only SQL query, returning its rows.

    The query is re-validated before execution, a LIMIT is enforced, and the
    connection is read-only. At most MAX_EXECUTION_ATTEMPTS calls are allowed
    per user turn.

    Args:
        sql: A single SQLite SELECT query.

    Returns:
        {"status": "success", "executed_sql", "columns", "rows", "row_count", "truncated"}
        or {"status": "error", "error_type": ..., "errors": [...]}.
    """
    attempt = register_execution_attempt(tool_context)
    if attempt > MAX_EXECUTION_ATTEMPTS:
        return {
            "status": "error",
            "error_type": "attempt_limit",
            "errors": [
                f"Execution attempt limit ({MAX_EXECUTION_ATTEMPTS}) reached for this "
                "question. Stop retrying and explain the problem to the user."
            ],
        }

    try:
        validation, query_result = run_validated_query(get_engine(), sql)
    except SQLAlchemyError as exc:
        return {
            "status": "error",
            "error_type": "database",
            "errors": [str(getattr(exc, "orig", exc))],
            "submitted_sql": sql,
            "attempt": attempt,
        }

    if query_result is None:
        return {**validation_error_response(validation), "attempt": attempt}

    return {
        "status": "success",
        "executed_sql": query_result.sql,
        "columns": query_result.columns,
        "rows": query_result.rows,
        "row_count": query_result.row_count,
        "truncated": query_result.truncated,
        "attempt": attempt,
    }
