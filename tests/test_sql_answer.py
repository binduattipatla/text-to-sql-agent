"""Tests for the SQLAnswer structured output model. No LLM calls."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models.sql_answer import SQLAnswer  # noqa: E402


def test_answered_response_round_trips_through_json() -> None:
    answer = SQLAnswer(
        user_question="What payment methods are used most often?",
        status="answered",
        sql="SELECT payment_method, COUNT(*) AS n FROM payments GROUP BY 1 ORDER BY n DESC",
        answer_summary="Credit card is the most common payment method.",
        relevant_tables=["payments"],
    )

    restored = SQLAnswer.model_validate_json(answer.model_dump_json())

    assert restored == answer


def test_optional_fields_have_safe_defaults() -> None:
    answer = SQLAnswer(
        user_question="Show employee salaries.",
        status="unsupported",
        answer_summary="There is no employee or salary data in this database.",
    )

    assert answer.sql is None
    assert answer.assumptions == []
    assert answer.clarification_question is None


def test_unknown_status_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SQLAnswer(user_question="q", status="maybe", answer_summary="a")
