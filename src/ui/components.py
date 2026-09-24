"""Streamlit rendering helpers for the Text-to-SQL chat app."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.models.sql_answer import SQLAnswer
from src.models.sql_models import QueryResult
from src.services.agent_service import AgentTurn, ToolCallTrace, format_arguments

STATUS_LABELS: dict[str, tuple[str, str]] = {
    "answered": ("Answered", "green"),
    "clarification_needed": ("Needs clarification", "orange"),
    "unsupported": ("Not supported by this database", "gray"),
    "failed": ("Could not answer", "red"),
}

EXAMPLE_QUESTIONS: list[str] = [
    "Which customers placed the most orders?",
    "Which states have the highest total completed order value?",
    "What payment methods are used most often?",
    "What is the monthly revenue from completed orders?",
    "Which products have never been ordered?",
]


def render_status_badge(answer: SQLAnswer) -> None:
    """Show a colored badge describing the answer status."""
    label, color = STATUS_LABELS.get(answer.status, (answer.status, "gray"))
    st.badge(label, color=color)


def render_result_table(query_result: QueryResult) -> None:
    """Render query rows as an interactive table."""
    frame = pd.DataFrame(query_result.rows, columns=query_result.columns)
    st.dataframe(frame, hide_index=True, width="stretch")
    caption = f"{query_result.row_count} row(s)"
    if query_result.truncated:
        caption += " - truncated to the configured row limit"
    st.caption(caption)


def describe_trace(trace: ToolCallTrace) -> str:
    """One-line description of a tool call for the agent-steps panel."""
    icon = {"success": "✅", "error": "⚠️"}.get(trace.status or "", "•")
    return f"{icon} `{trace.tool_name}`"


def render_tool_trace(tool_calls: list[ToolCallTrace]) -> None:
    """Show each tool the agent called, with SQL and any errors it hit."""
    with st.expander(f"Agent steps ({len(tool_calls)} tool calls)"):
        for trace in tool_calls:
            st.markdown(describe_trace(trace))
            sql = trace.arguments.get("sql")
            if sql:
                st.code(sql, language="sql")
            elif trace.arguments:
                st.caption(format_arguments(trace.arguments))
            for error in trace.errors:
                st.caption(f"Error: {error}")


def render_answer(turn: AgentTurn, query_result: QueryResult | None) -> None:
    """Render a full assistant turn: status, answer, SQL, results, and trace."""
    answer = turn.answer
    render_status_badge(answer)
    st.markdown(answer.answer_summary)

    if answer.clarification_question:
        st.info(answer.clarification_question)
    if answer.assumptions:
        st.caption("Assumptions: " + "; ".join(answer.assumptions))

    if query_result is not None:
        render_result_table(query_result)
    if answer.sql:
        with st.expander("SQL query", expanded=query_result is None):
            st.code(query_result.sql if query_result else answer.sql, language="sql")
            if answer.explanation:
                st.caption(answer.explanation)
    if turn.tool_calls:
        render_tool_trace(turn.tool_calls)


def render_schema_sidebar(schema: dict[str, Any]) -> None:
    """List every table and its columns in the sidebar."""
    st.subheader("Database schema")
    for table_name, table in schema["tables"].items():
        with st.expander(table_name):
            foreign_keys = {fk["column"]: fk for fk in table["foreign_keys"]}
            for column in table["columns"]:
                markers = []
                if column["primary_key"]:
                    markers.append("PK")
                if column["name"] in foreign_keys:
                    fk = foreign_keys[column["name"]]
                    markers.append(f"FK → {fk['references_table']}.{fk['references_column']}")
                suffix = f"  _{', '.join(markers)}_" if markers else ""
                st.markdown(f"`{column['name']}` {column['type'].lower()}{suffix}")
