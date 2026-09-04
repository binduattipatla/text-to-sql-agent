"""Local smoke test for the Phase 2 schema-analysis agent.

Sends one question through the real agent (a live Gemini call) and prints
the structured schema-analysis response. Requires GOOGLE_API_KEY to be set,
since this exercises the actual LLM rather than a mock.

Usage:
    python scripts/smoke_test_agent.py "Which customers placed the most orders?"
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dotenv import load_dotenv

load_dotenv(ROOT_DIR / ".env")

DEFAULT_QUESTION = "Which customers placed the most orders?"


async def main() -> None:
    if not os.environ.get("GOOGLE_API_KEY"):
        print(
            "GOOGLE_API_KEY is not set. Add it to .env before running a live "
            "agent smoke test.",
            file=sys.stderr,
        )
        sys.exit(1)

    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    from src.agent.agent import root_agent

    question = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_QUESTION

    session_service = InMemorySessionService()
    runner = Runner(
        agent=root_agent,
        app_name="text_to_sql_agent",
        session_service=session_service,
    )
    session = await session_service.create_session(
        app_name="text_to_sql_agent", user_id="local-smoke-test"
    )

    print(f"[user]: {question}")
    content = types.Content(role="user", parts=[types.Part(text=question)])
    async for event in runner.run_async(
        user_id=session.user_id, session_id=session.id, new_message=content
    ):
        if event.content and event.content.parts:
            text = "".join(part.text or "" for part in event.content.parts)
            if text:
                print(f"[{event.author}]: {text}")


if __name__ == "__main__":
    asyncio.run(main())
