"""Pydantic models for SQL validation and query execution results."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SQLValidationResult(BaseModel):
    """Outcome of running a candidate SQL query through the guardrails."""

    is_valid: bool = Field(description="Whether the query passed every guardrail.")
    original_sql: str = Field(description="The SQL exactly as it was submitted.")
    safe_sql: str | None = Field(
        default=None,
        description="Normalized SQL with a row LIMIT enforced; set only when valid.",
    )
    referenced_tables: list[str] = Field(
        default_factory=list,
        description="Real database tables the query reads from (CTE names excluded).",
    )
    errors: list[str] = Field(
        default_factory=list,
        description="Human-readable reasons the query was rejected.",
    )


class QueryResult(BaseModel):
    """Rows returned from executing a validated, read-only query."""

    sql: str = Field(description="The exact SQL that was executed.")
    columns: list[str] = Field(description="Result column names, in order.")
    rows: list[list[Any]] = Field(description="Result rows as JSON-friendly lists.")
    row_count: int = Field(description="Number of rows returned.")
    truncated: bool = Field(
        default=False,
        description="True when more rows existed than the configured row cap.",
    )
