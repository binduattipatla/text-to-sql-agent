"""Structured output model for the Phase 2 schema-analysis agent."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SchemaAnalysis(BaseModel):
    """The agent's structured answer to "what schema would answer this question".

    This is schema reasoning only - no SQL, no query results.
    """

    user_question: str = Field(description="The original natural-language question.")
    relevant_tables: list[str] = Field(
        description="Table names required to answer the question."
    )
    relevant_columns: dict[str, list[str]] = Field(
        description="Relevant column names, keyed by table name."
    )
    relationships: list[str] = Field(
        description=(
            "Foreign-key relationships needed, formatted as "
            "'table.column -> other_table.other_column'."
        )
    )
    reasoning_summary: str = Field(
        description="Short, user-safe explanation of the schema reasoning."
    )
    supported: bool = Field(
        description="Whether the current database schema can answer the question."
    )
    clarification_needed: bool = Field(
        description="Whether the question is ambiguous enough to require clarification."
    )
    clarification_question: str | None = Field(
        default=None,
        description="The clarification question to ask, if clarification_needed is true.",
    )
