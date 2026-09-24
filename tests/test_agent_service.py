"""End-to-end tests of the agent loop using a scripted fake LLM.

The fake model replays a fixed sequence of responses (tool calls, then a
final JSON answer), so the real ADK Runner, real tools, guardrails, and a
real seeded SQLite database are exercised without any network calls.
"""

from __future__ import annotations

import json
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from google.adk.models import LlmCapabilities
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data.seed_database import create_and_seed_database  # noqa: E402
from src.agent.agent import build_agent  # noqa: E402
from src.database.connection import get_engine  # noqa: E402
from src.models.sql_answer import SQLAnswer  # noqa: E402
from src.services.agent_service import (  # noqa: E402
    TextToSQLService,
    load_result_table,
    parse_agent_response,
    strip_code_fence,
)

PAYMENT_SQL = (
    "SELECT payment_method, COUNT(*) AS payment_count FROM payments "
    "GROUP BY payment_method ORDER BY payment_count DESC"
)


class ScriptedLlm(BaseLlm):
    """A BaseLlm that returns pre-scripted responses, one per model call."""

    script: list[types.Content]
    requests: list[LlmRequest] = []

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(output_schema_and_tools=True)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        self.requests.append(llm_request)
        yield LlmResponse(content=self.script[len(self.requests) - 1])


def tool_call(name: str, **arguments: str) -> types.Content:
    return types.Content(
        role="model",
        parts=[types.Part(function_call=types.FunctionCall(name=name, args=arguments))],
    )


def final_answer(answer: SQLAnswer) -> types.Content:
    return types.Content(role="model", parts=[types.Part(text=answer.model_dump_json())])


@pytest.fixture()
def seeded_test_database(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'service_test.db'}")
    create_and_seed_database(get_engine())


def make_service(script: list[types.Content]) -> tuple[TextToSQLService, ScriptedLlm]:
    llm = ScriptedLlm(model="scripted", script=script, requests=[])
    return TextToSQLService(agent=build_agent_with_model(llm)), llm


def build_agent_with_model(llm: BaseLlm):
    agent = build_agent()
    agent.model = llm
    return agent


def test_agent_loop_executes_sql_and_returns_structured_answer(seeded_test_database) -> None:
    expected = SQLAnswer(
        user_question="What payment methods are used most often?",
        status="answered",
        sql=PAYMENT_SQL,
        answer_summary="Credit card is the most used payment method.",
        relevant_tables=["payments"],
    )
    service, llm = make_service(
        [
            tool_call("inspect_database_schema"),
            tool_call("execute_sql_query", sql=PAYMENT_SQL),
            final_answer(expected),
        ]
    )
    try:
        turn = service.ask(expected.user_question, service.create_session())
    finally:
        service.close()

    assert turn.answer == expected
    assert [trace.tool_name for trace in turn.tool_calls] == [
        "inspect_database_schema",
        "execute_sql_query",
    ]
    assert all(trace.status == "success" for trace in turn.tool_calls)

    sql_tool_response = llm.requests[2].contents[-1].parts[0].function_response.response
    assert sql_tool_response["status"] == "success"
    assert sql_tool_response["columns"] == ["payment_method", "payment_count"]


def test_agent_sees_sql_errors_so_it_can_self_correct(seeded_test_database) -> None:
    broken_sql = "SELECT pay_method FROM payments"
    service, llm = make_service(
        [
            tool_call("execute_sql_query", sql=broken_sql),
            tool_call("execute_sql_query", sql=PAYMENT_SQL),
            final_answer(
                SQLAnswer(
                    user_question="q", status="answered", sql=PAYMENT_SQL, answer_summary="a"
                )
            ),
        ]
    )
    try:
        turn = service.ask("q", service.create_session())
    finally:
        service.close()

    first, second = turn.tool_calls
    assert first.status == "error"
    assert "pay_method" in first.errors[0]
    assert second.status == "success"

    error_seen_by_model = llm.requests[1].contents[-1].parts[0].function_response.response
    assert error_seen_by_model["error_type"] == "database"


def test_parse_agent_response_handles_code_fences() -> None:
    payload = {"user_question": "q", "status": "unsupported", "answer_summary": "no data"}
    text = f"```json\n{json.dumps(payload)}\n```"

    assert parse_agent_response(text, "q").status == "unsupported"


def test_parse_agent_response_falls_back_on_invalid_json() -> None:
    answer = parse_agent_response("Sorry, something went wrong.", "q")

    assert answer.status == "failed"
    assert answer.user_question == "q"
    assert "went wrong" in answer.answer_summary


def test_strip_code_fence_leaves_plain_text_alone() -> None:
    assert strip_code_fence('  {"a": 1} ') == '{"a": 1}'


def test_load_result_table_reruns_sql_through_guardrails(seeded_test_database) -> None:
    answer = SQLAnswer(user_question="q", status="answered", sql=PAYMENT_SQL, answer_summary="a")

    result = load_result_table(answer)

    assert result is not None
    assert result.columns == ["payment_method", "payment_count"]
    assert "LIMIT" in result.sql


def test_load_result_table_refuses_unsafe_sql(seeded_test_database) -> None:
    answer = SQLAnswer(
        user_question="q", status="answered", sql="DELETE FROM payments", answer_summary="a"
    )

    assert load_result_table(answer) is None


def test_load_result_table_skips_unanswered(seeded_test_database) -> None:
    answer = SQLAnswer(user_question="q", status="unsupported", answer_summary="a")

    assert load_result_table(answer) is None
