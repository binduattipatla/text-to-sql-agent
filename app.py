"""Phase 1 placeholder entry point.

Renders the inspected database schema so the foundation can be sanity
checked end-to-end. The real chat / query-generation UI comes in a later
phase.
"""

import streamlit as st

from src.database.connection import get_engine
from src.tools.schema_tool import get_schema_tool

st.set_page_config(page_title="Text-to-SQL Agent", page_icon="🗄️")
st.title("Text-to-SQL Agent")
st.caption("Phase 1: project foundation, database, and schema inspection.")

engine = get_engine()
schema = get_schema_tool(engine)

st.subheader("Inspected database schema")
st.json(schema)
