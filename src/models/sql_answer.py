"""Structured final response of the Text-to-SQL agent."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AnswerStatus = Literal["answered", "clarification_needed", "unsupported", "failed"]


class SQLAnswer(BaseModel):
    """What the agent returns after it has (or has not) answered a question.

    `sql` is the exact query whose results back `answer_summary`. The app
    re-runs it through the guardrails to display the result table, so the
    LLM never has to reproduce rows itself.
    """

    user_question: str = Field(description="The original natural-language question.")
    status: AnswerStatus = Field(
        description=(
            "answered: SQL ran and the answer is grounded in its rows. "
            "clarification_needed: the question is ambiguous in a way that changes the answer. "
            "unsupported: the schema cannot answer it, or it asks to modify data. "
            "failed: SQL kept failing after retries."
        )
    )
    sql: str | None = Field(
        default=None,
        description="The final SQL query that was executed successfully, if any.",
    )
    answer_summary: str = Field(
        description="Concise natural-language answer based only on the returned rows."
    )
    explanation: str = Field(
        default="",
        description="One or two sentences on how the query answers the question.",
    )
    relevant_tables: list[str] = Field(
        default_factory=list,
        description="Database tables used to answer the question.",
    )
    assumptions: list[str] = Field(
        default_factory=list,
        description="Interpretation choices made, e.g. 'Only completed orders count as revenue.'",
    )
    clarification_question: str | None = Field(
        default=None,
        description="A single clarifying question, only when status is clarification_needed.",
    )
