"""UI tests for app.py using Streamlit's AppTest harness.

The agent call is replaced with a canned AgentTurn, so these tests cover
rendering and wiring only - no LLM calls are made.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models.sql_answer import SQLAnswer  # noqa: E402
from src.services.agent_service import AgentTurn, TextToSQLService, ToolCallTrace  # noqa: E402

APP_PATH = str(ROOT_DIR / "app.py")
CANNED_SQL = "SELECT city, COUNT(*) AS customer_count FROM customers GROUP BY city"


@pytest.fixture(autouse=True)
def temp_database(tmp_path, monkeypatch) -> None:
    """Point the app at an empty temp database; the app seeds it on launch."""
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app_test.db'}")


def canned_ask(self: TextToSQLService, question: str, session_id: str) -> AgentTurn:
    return AgentTurn(
        answer=SQLAnswer(
            user_question=question,
            status="answered",
            sql=CANNED_SQL,
            answer_summary="Customers are spread across several cities.",
            relevant_tables=["customers"],
        ),
        tool_calls=[
            ToolCallTrace(
                tool_name="execute_sql_query", arguments={"sql": CANNED_SQL}, status="success"
            )
        ],
    )


def test_app_without_api_key_disables_chat(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    app = AppTest.from_file(APP_PATH, default_timeout=30).run()

    assert not app.exception
    assert app.title[0].value == "Text-to-SQL Agent"
    assert any("GOOGLE_API_KEY" in warning.value for warning in app.sidebar.warning)
    assert app.chat_input[0].disabled


def test_app_seeds_database_and_lists_schema(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    app = AppTest.from_file(APP_PATH, default_timeout=30).run()

    table_labels = {expander.label for expander in app.sidebar.expander}
    assert {"customers", "orders", "payments"} <= table_labels


def test_question_renders_answer_sql_and_results(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(TextToSQLService, "ask", canned_ask)

    app = AppTest.from_file(APP_PATH, default_timeout=30).run()
    app.chat_input[0].set_value("Which city has the most customers?").run()

    assert not app.exception
    assert any("several cities" in md.value for md in app.markdown)
    assert any("customer_count" in code.value for code in app.code)
    assert list(app.dataframe[0].value.columns) == ["city", "customer_count"]
