"""Tests that the ADK agent module and root_agent are wired up correctly.

These only verify import/construction - no live Gemini calls are made.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def test_agent_module_imports() -> None:
    from src.agent import agent as agent_module

    assert agent_module is not None


def test_root_agent_is_exposed_and_configured() -> None:
    from google.adk.agents import Agent

    from src.agent.agent import AGENT_NAME, root_agent
    from src.models.sql_answer import SQLAnswer
    from src.tools.schema_tool import inspect_database_schema
    from src.tools.sql_tools import execute_sql_query, validate_sql_query

    assert isinstance(root_agent, Agent)
    assert root_agent.name == AGENT_NAME
    assert root_agent.output_schema is SQLAnswer
    for tool in (inspect_database_schema, validate_sql_query, execute_sql_query):
        assert tool in root_agent.tools


def test_build_agent_accepts_model_override() -> None:
    from src.agent.agent import build_agent

    assert build_agent("gemini-test-model").model == "gemini-test-model"


def test_instruction_mentions_every_tool_and_attempt_cap() -> None:
    from src.prompts.text_to_sql import TEXT_TO_SQL_INSTRUCTION
    from src.tools.sql_tools import MAX_EXECUTION_ATTEMPTS

    for tool_name in ("inspect_database_schema", "execute_sql_query"):
        assert tool_name in TEXT_TO_SQL_INSTRUCTION
    assert f"at most {MAX_EXECUTION_ATTEMPTS}" in TEXT_TO_SQL_INSTRUCTION


def test_agent_package_exposes_root_agent_for_adk_discovery() -> None:
    """Mirrors how `adk run`/`adk web` discover the agent: import the
    package, fall back to its `agent` submodule, and read `root_agent`."""
    from src import agent as agent_package

    assert hasattr(agent_package, "agent")
    assert hasattr(agent_package.agent, "root_agent")
