"""Application-facing wrapper around the ADK Runner.

The UI talks to `TextToSQLService` instead of to ADK directly. The service:
- owns the Runner and an in-memory session store,
- runs async ADK calls on one long-lived background event loop (so the
  underlying HTTP clients are never bound to a closed loop between
  Streamlit reruns),
- records a trace of every tool call the agent made, and
- parses the agent's final JSON into a typed `SQLAnswer`.
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
from collections.abc import Coroutine
from typing import Any, TypeVar

from google.adk.agents import BaseAgent
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, Field, ValidationError

from src.database.connection import get_engine
from src.models.sql_answer import SQLAnswer
from src.models.sql_models import QueryResult
from src.tools.sql_tools import run_validated_query

APP_NAME = "text_to_sql_agent"
DEFAULT_USER_ID = "streamlit-user"
CODE_FENCE_PATTERN = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)

ResultT = TypeVar("ResultT")


class ToolCallTrace(BaseModel):
    """One tool call made by the agent and the status of its response."""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: str | None = None
    errors: list[str] = Field(default_factory=list)


class AgentTurn(BaseModel):
    """Everything the UI needs to render one question/answer exchange."""

    answer: SQLAnswer
    tool_calls: list[ToolCallTrace] = Field(default_factory=list)


def strip_code_fence(text: str) -> str:
    """Remove a surrounding ```json fence if the model added one."""
    stripped = text.strip()
    match = CODE_FENCE_PATTERN.match(stripped)
    return match.group(1) if match else stripped


def parse_agent_response(text: str, question: str) -> SQLAnswer:
    """Parse the agent's final text into a SQLAnswer, degrading gracefully."""
    try:
        return SQLAnswer.model_validate_json(strip_code_fence(text))
    except ValidationError:
        return SQLAnswer(
            user_question=question,
            status="failed",
            answer_summary=text.strip() or "The agent did not return an answer.",
        )


def get_event_text(event: Event) -> str:
    """Concatenate the visible text parts of an event."""
    if not event.content or not event.content.parts:
        return ""
    return "".join(part.text or "" for part in event.content.parts if not part.thought)


def record_tool_activity(event: Event, traces: list[ToolCallTrace]) -> None:
    """Append tool calls from `event`, and attach tool responses to their calls."""
    for function_call in event.get_function_calls():
        traces.append(
            ToolCallTrace(tool_name=function_call.name or "", arguments=function_call.args or {})
        )

    for function_response in event.get_function_responses():
        response = function_response.response or {}
        pending = next(
            (
                trace
                for trace in traces
                if trace.tool_name == function_response.name and trace.status is None
            ),
            None,
        )
        if pending is None:
            continue
        pending.status = str(response.get("status", "unknown"))
        pending.errors = [str(error) for error in response.get("errors", [])]


def load_result_table(answer: SQLAnswer) -> QueryResult | None:
    """Re-run the answer's SQL through the guardrails to get displayable rows."""
    if answer.status != "answered" or not answer.sql:
        return None
    _, query_result = run_validated_query(get_engine(), answer.sql)
    return query_result


class TextToSQLService:
    """Synchronous facade over the async ADK Runner, safe to reuse across reruns."""

    def __init__(self, agent: BaseAgent, user_id: str = DEFAULT_USER_ID) -> None:
        self.user_id = user_id
        self.session_service = InMemorySessionService()
        self.runner = Runner(
            agent=agent, app_name=APP_NAME, session_service=self.session_service
        )
        self._loop = asyncio.new_event_loop()
        self._loop_thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._loop_thread.start()

    def _run(self, coroutine: Coroutine[Any, Any, ResultT]) -> ResultT:
        return asyncio.run_coroutine_threadsafe(coroutine, self._loop).result()

    def create_session(self) -> str:
        """Start a new conversation and return its session id."""
        session = self._run(
            self.session_service.create_session(app_name=APP_NAME, user_id=self.user_id)
        )
        return session.id

    async def ask_async(self, question: str, session_id: str) -> AgentTurn:
        """Send one question to the agent and collect its final answer and tool trace."""
        message = types.Content(role="user", parts=[types.Part(text=question)])
        traces: list[ToolCallTrace] = []
        final_text = ""

        async for event in self.runner.run_async(
            user_id=self.user_id, session_id=session_id, new_message=message
        ):
            record_tool_activity(event, traces)
            if event.is_final_response():
                final_text = get_event_text(event) or final_text

        return AgentTurn(answer=parse_agent_response(final_text, question), tool_calls=traces)

    def ask(self, question: str, session_id: str) -> AgentTurn:
        """Blocking version of `ask_async` for Streamlit and scripts."""
        return self._run(self.ask_async(question, session_id))

    def close(self) -> None:
        """Stop the background event loop."""
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._loop_thread.join(timeout=5)


def format_arguments(arguments: dict[str, Any]) -> str:
    """Render tool-call arguments compactly for display."""
    return json.dumps(arguments, ensure_ascii=False) if arguments else ""
