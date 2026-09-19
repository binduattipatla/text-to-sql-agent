"""Text-to-SQL ADK agent.

Given a natural-language analytics question, the agent inspects the live
schema, writes a SQLite query, runs it through the guarded execution tool,
self-corrects on errors (with a hard attempt cap), and returns a structured
`SQLAnswer` grounded in the returned rows.

When the ADK CLI/web server loads this module, it only adds this file's
parent folder to sys.path, not the project root. The bootstrap below makes
`from src....` imports work regardless of how the module is loaded (ADK
CLI, pytest, Streamlit, or a plain script).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from google.adk.agents import Agent  # noqa: E402

from src.agent.config import get_model_name  # noqa: E402
from src.models.sql_answer import SQLAnswer  # noqa: E402
from src.prompts.text_to_sql import TEXT_TO_SQL_INSTRUCTION  # noqa: E402
from src.tools.schema_tool import inspect_database_schema  # noqa: E402
from src.tools.sql_tools import execute_sql_query, validate_sql_query  # noqa: E402

AGENT_NAME = "text_to_sql_agent"


def build_agent(model_name: str | None = None) -> Agent:
    """Construct the Text-to-SQL agent, optionally overriding the Gemini model."""
    return Agent(
        name=AGENT_NAME,
        model=model_name or get_model_name(),
        description=(
            "Answers natural-language questions about the database by writing, "
            "validating, and executing read-only SQL."
        ),
        instruction=TEXT_TO_SQL_INSTRUCTION,
        tools=[inspect_database_schema, validate_sql_query, execute_sql_query],
        output_schema=SQLAnswer,
    )


root_agent = build_agent()
