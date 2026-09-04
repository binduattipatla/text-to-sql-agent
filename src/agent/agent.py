"""Phase 2 schema-analysis agent.

Given a natural-language analytics question, this agent inspects the live
database schema via a tool call and returns a structured description of
which tables, columns, and relationships would be needed to answer it. It
never generates or executes SQL - that is a later phase.

When the ADK CLI/web server loads this module, it only adds this file's
parent folder to sys.path, not the project root. The bootstrap below makes
`from src....` imports work regardless of how the module is loaded (ADK
CLI, pytest, or a plain script) - the same pattern already used in
data/seed_database.py and tests/test_schema_inspector.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from google.adk.agents import Agent  # noqa: E402

from src.agent.config import get_model_name  # noqa: E402
from src.models.schema_analysis import SchemaAnalysis  # noqa: E402
from src.tools.schema_tool import inspect_database_schema  # noqa: E402

INSTRUCTION = """
You are the schema-analysis stage of a Text-to-SQL system.

Your job is to understand a user's analytical question and determine what
database schema elements (tables, columns, relationships) would be needed
to answer it. You do NOT generate SQL and you do NOT execute anything.

Rules:
- Always call the `inspect_database_schema` tool first to discover the
  actual tables, columns, primary keys, and foreign keys. Never answer from
  assumption or memory.
- Never invent tables, columns, relationships, or query results that the
  tool did not report.
- Prefer using the actual foreign-key relationships returned by the tool
  when describing how tables relate to each other.
- If the schema cannot answer the question (required tables or columns do
  not exist), set supported=false and briefly explain why in
  reasoning_summary.
- If the question is genuinely ambiguous in a way that changes which
  columns, filters, or tables apply (for example, whether cancelled orders
  should count), set clarification_needed=true and ask one concise
  clarification_question. Otherwise leave clarification_question empty.
- Keep reasoning_summary short (1-3 sentences) and user-safe. Do not expose
  internal chain-of-thought, planning steps, or tool-call mechanics.
- Do not perform calculations or claim to have queried data. This phase
  only identifies relevant schema elements, nothing more.
"""

root_agent = Agent(
    name="schema_analyst",
    model=get_model_name(),
    description=(
        "Analyzes a natural-language question against the live database "
        "schema and identifies the tables, columns, and relationships "
        "needed to answer it. Does not generate or execute SQL."
    ),
    instruction=INSTRUCTION,
    tools=[inspect_database_schema],
    output_schema=SchemaAnalysis,
)
