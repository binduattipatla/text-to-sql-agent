"""Live smoke test for the Text-to-SQL agent.

Sends one question through the real agent (a live Gemini call), then prints
the structured answer, the agent's tool calls, and the result rows.
Requires GOOGLE_API_KEY to be set.

Usage:
    python scripts/smoke_test_agent.py "Which customers placed the most orders?"
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT_DIR / ".env")

DEFAULT_QUESTION = "Which customers placed the most orders?"


def main() -> None:
    if not os.environ.get("GOOGLE_API_KEY"):
        print("GOOGLE_API_KEY is not set. Add it to .env first.", file=sys.stderr)
        sys.exit(1)

    from src.agent.agent import root_agent
    from src.services.agent_service import TextToSQLService, load_result_table

    question = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_QUESTION
    service = TextToSQLService(agent=root_agent, user_id="local-smoke-test")
    try:
        turn = service.ask(question, service.create_session())
    finally:
        service.close()

    print(f"[question] {question}\n")
    for trace in turn.tool_calls:
        print(f"[tool] {trace.tool_name} -> {trace.status} {trace.errors or ''}")
    print("\n[answer]")
    print(turn.answer.model_dump_json(indent=2))

    query_result = load_result_table(turn.answer)
    if query_result:
        print(f"\n[rows] {query_result.columns}")
        for row in query_result.rows[:10]:
            print(f"  {row}")


if __name__ == "__main__":
    main()
