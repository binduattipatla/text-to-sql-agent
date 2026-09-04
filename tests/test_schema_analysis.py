"""Tests for the SchemaAnalysis structured output model. No LLM calls."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models.schema_analysis import SchemaAnalysis  # noqa: E402


def test_valid_supported_analysis() -> None:
    analysis = SchemaAnalysis(
        user_question="Which customers spent the most?",
        relevant_tables=["customers", "orders"],
        relevant_columns={
            "customers": ["customer_id", "name"],
            "orders": ["customer_id", "total_amount", "status"],
        },
        relationships=["orders.customer_id -> customers.customer_id"],
        reasoning_summary=(
            "Customer identity comes from customers and spending comes from orders."
        ),
        supported=True,
        clarification_needed=False,
        clarification_question=None,
    )

    assert analysis.supported is True
    assert analysis.relevant_tables == ["customers", "orders"]


def test_unsupported_question() -> None:
    analysis = SchemaAnalysis(
        user_question="Show employee salaries by department.",
        relevant_tables=[],
        relevant_columns={},
        relationships=[],
        reasoning_summary="The schema has no employee, salary, or department data.",
        supported=False,
        clarification_needed=False,
        clarification_question=None,
    )

    assert analysis.supported is False


def test_clarification_needed_analysis() -> None:
    analysis = SchemaAnalysis(
        user_question="What are the best-selling product categories?",
        relevant_tables=["products", "order_items"],
        relevant_columns={
            "products": ["product_id", "category"],
            "order_items": ["product_id", "quantity"],
        },
        relationships=["order_items.product_id -> products.product_id"],
        reasoning_summary="Unclear whether cancelled orders should count as sales.",
        supported=True,
        clarification_needed=True,
        clarification_question="Should cancelled orders count toward best-selling totals?",
    )

    assert analysis.clarification_needed is True
    assert analysis.clarification_question is not None


def test_missing_required_field_raises() -> None:
    with pytest.raises(ValidationError):
        SchemaAnalysis(relevant_tables=["customers"])
