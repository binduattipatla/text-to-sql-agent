"""Streamlit chat UI for the Text-to-SQL agent.

Run with:
    streamlit run app.py
"""

from __future__ import annotations

import os
from typing import Any

import streamlit as st
from dotenv import load_dotenv

from data.seed_database import create_and_seed_database
from src.agent.agent import root_agent
from src.agent.config import get_model_name
from src.database.connection import get_engine
from src.database.schema_inspector import get_table_names
from src.services.agent_service import AgentTurn, TextToSQLService, load_result_table
from src.tools.schema_tool import get_schema_tool
from src.ui.components import EXAMPLE_QUESTIONS, render_answer, render_schema_sidebar

load_dotenv()


@st.cache_resource
def get_service() -> TextToSQLService:
    """One agent service per Streamlit server process."""
    return TextToSQLService(agent=root_agent)


def ensure_database_seeded() -> None:
    """Seed the sample database on first launch so the app works out of the box."""
    engine = get_engine()
    if not get_table_names(engine):
        create_and_seed_database(engine)


def reset_conversation() -> None:
    st.session_state.messages = []
    st.session_state.session_id = get_service().create_session()


def init_session_state() -> None:
    if "session_id" not in st.session_state:
        reset_conversation()


def render_history() -> None:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.markdown(message["content"])
            else:
                render_answer(message["turn"], message["result"])


def answer_question(question: str) -> dict[str, Any]:
    """Run the agent and return an assistant message for the history."""
    turn: AgentTurn = get_service().ask(question, st.session_state.session_id)
    return {"role": "assistant", "turn": turn, "result": load_result_table(turn.answer)}


def render_sidebar(api_key_present: bool) -> str | None:
    """Render the sidebar and return an example question if one was clicked."""
    with st.sidebar:
        st.caption(f"Model: `{get_model_name()}`")
        if not api_key_present:
            st.warning("Set GOOGLE_API_KEY in .env to start asking questions.")
        st.button("New conversation", on_click=reset_conversation, width="stretch")

        st.subheader("Try asking")
        clicked = None
        for example in EXAMPLE_QUESTIONS:
            if st.button(example, width="stretch", disabled=not api_key_present):
                clicked = example

        render_schema_sidebar(get_schema_tool(get_engine()))
    return clicked


def main() -> None:
    st.set_page_config(page_title="Text-to-SQL Agent", page_icon="🗄️", layout="wide")
    st.title("Text-to-SQL Agent")
    st.caption(
        "Ask a question about the e-commerce database. The agent writes SQL, "
        "validates it, runs it read-only, and explains the result."
    )

    ensure_database_seeded()
    init_session_state()
    api_key_present = bool(os.environ.get("GOOGLE_API_KEY"))

    example_question = render_sidebar(api_key_present)
    render_history()

    typed_question = st.chat_input(
        "e.g. Which city has the most customers?", disabled=not api_key_present
    )
    question = typed_question or example_question
    if not question:
        return

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking, writing SQL, and checking results..."):
            try:
                assistant_message = answer_question(question)
            except Exception as exc:  # noqa: BLE001 - surface any agent failure in the UI
                st.error(f"The agent failed: {exc}")
                return
        render_answer(assistant_message["turn"], assistant_message["result"])
    st.session_state.messages.append(assistant_message)


main()
