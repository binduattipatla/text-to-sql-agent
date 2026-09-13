"""Read-only query execution.

This module never decides whether SQL is safe - that is the guardrails'
job. It adds a second, independent layer of defense: SQLite connections are
switched to `PRAGMA query_only` for the duration of the query, every
transaction is rolled back, and the number of fetched rows is capped.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

from sqlalchemy.engine import Connection, Engine

from src.models.sql_models import QueryResult


def to_json_value(value: Any) -> Any:
    """Convert a database value into something JSON-serializable."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (dt.date, dt.datetime, dt.time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    return value


def is_sqlite(engine: Engine) -> bool:
    """Return True if the engine talks to SQLite."""
    return engine.dialect.name == "sqlite"


def set_sqlite_query_only(connection: Connection, enabled: bool) -> None:
    """Toggle SQLite's query_only pragma, which makes the connection refuse writes."""
    connection.exec_driver_sql(f"PRAGMA query_only = {'ON' if enabled else 'OFF'}")


def execute_read_only_query(engine: Engine, sql: str, max_rows: int) -> QueryResult:
    """Execute `sql` on a read-only connection and return at most `max_rows` rows.

    Database errors propagate to the caller so the agent can see them and
    correct its query.
    """
    with engine.connect() as connection:
        sqlite_engine = is_sqlite(engine)
        if sqlite_engine:
            set_sqlite_query_only(connection, enabled=True)
        try:
            cursor_result = connection.exec_driver_sql(sql)
            columns = list(cursor_result.keys())
            fetched_rows = cursor_result.fetchmany(max_rows + 1)
        finally:
            connection.rollback()
            if sqlite_engine:
                set_sqlite_query_only(connection, enabled=False)

    truncated = len(fetched_rows) > max_rows
    rows = [[to_json_value(value) for value in row] for row in fetched_rows[:max_rows]]
    return QueryResult(
        sql=sql,
        columns=columns,
        rows=rows,
        row_count=len(rows),
        truncated=truncated,
    )
