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

    from src.agent.agent import root_agent
    from src.models.schema_analysis import SchemaAnalysis
    from src.tools.schema_tool import inspect_database_schema

    assert isinstance(root_agent, Agent)
    assert root_agent.name == "schema_analyst"
    assert root_agent.output_schema is SchemaAnalysis
    assert inspect_database_schema in root_agent.tools


def test_agent_package_exposes_root_agent_for_adk_discovery() -> None:
    """Mirrors how `adk run`/`adk web` discover the agent: import the
    package, fall back to its `agent` submodule, and read `root_agent`."""
    from src import agent as agent_package

    assert hasattr(agent_package, "agent")
    assert hasattr(agent_package.agent, "root_agent")
