# Text-to-SQL Agent

Portfolio-quality Agentic Text-to-SQL application built with Python, Google
Agent Development Kit (ADK), Gemini, SQLAlchemy, SQLGlot, Pydantic, and
Streamlit.

## Status

**Phase 1 complete:** project foundation, SQLite database, and dynamic
schema inspection.

**Phase 2 complete:** a Google ADK agent that reasons about which tables,
columns, and relationships would be needed to answer a natural-language
question. **Phase 2 does not generate or execute SQL** - that is a later
phase. Guardrails and prompt layers beyond the schema-analysis instruction
are still scaffolded but not implemented.

## Architecture

```
User question
      |
      v
Google ADK Agent (schema_analyst)   <- src/agent/agent.py
      |
      | tool call: inspect_database_schema()
      v
Schema Tool                          <- src/tools/schema_tool.py
      |
      v
Schema Inspector (SQLAlchemy reflection)   <- src/database/schema_inspector.py
      |
      v
SQLite Database                      <- data/textsql.db
```

The agent calls `inspect_database_schema()` (no arguments - the database
engine is resolved internally, never exposed to the LLM) and returns a
structured `SchemaAnalysis`: relevant tables, relevant columns per table,
foreign-key relationships, a short reasoning summary, and whether the
question is supported or needs clarification.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
copy .env.example .env        # then fill in GOOGLE_API_KEY
```

`.env` supports:

```
GOOGLE_API_KEY=      # required for any live agent run
DATABASE_URL=sqlite:///data/textsql.db
GEMINI_MODEL=gemini-3.5-flash    # ADK's own current default model
```

## Seed the database

```bash
python data/seed_database.py
```

Creates `data/textsql.db`, a SQLite database with a deterministic
e-commerce dataset: `customers`, `products`, `orders`, `order_items`, and
`payments`, including customers with no orders, cancelled/pending/completed
orders, and multi-item orders.

## Run tests

```bash
pytest
```

All tests are hermetic and require no API key - Phase 2's structured
model, schema tool, and agent-wiring tests never call the live LLM.

## Run / test the agent

Standard ADK local dev commands, run from the project root, pointed
directly at the agent's own folder:

```bash
# Interactive chat in the terminal
adk run src/agent

# Single question, one-shot
adk run src/agent "Which customers placed the most orders?"

# Local web UI (chat + inspector) at http://localhost:8000
adk web src/agent
```

These require `GOOGLE_API_KEY` to be set - `adk` walks up from `src/agent`
to the project root and loads `.env` automatically.

A small standalone smoke-test script is also available, useful for
scripted/automated checks instead of the interactive CLI:

```bash
python scripts/smoke_test_agent.py "Which customers placed the most orders?"
```

## Example questions

Supported:
- "Which customers placed the most orders?" -> `customers` + `orders`
- "Which states have the highest total completed order value?" ->
  `customers.state`, `orders.customer_id`, `orders.total_amount`,
  `orders.status`
- "What payment methods are used most often?" -> `payments`

Ambiguous (may request clarification):
- "What are the best-selling product categories?" -> `products` +
  `order_items`, possibly `orders.status` if cancelled orders shouldn't
  count

Not supported by the current schema:
- "Show employee salaries by department." -> no employee/salary/department
  tables exist
- "Which customer is the happiest?" -> no satisfaction/sentiment data
  exists

## Inspect the schema (Phase 1 placeholder UI)

```bash
streamlit run app.py
```

## Project layout

```
src/
├── agent/
│   ├── agent.py        # root_agent: the schema-analysis ADK agent
│   └── config.py        # centralized Gemini model configuration
├── database/
│   ├── connection.py     # engine/session creation from DATABASE_URL
│   └── schema_inspector.py   # dynamic SQLAlchemy reflection
├── tools/
│   └── schema_tool.py    # get_schema_tool(engine) + inspect_database_schema() ADK tool
├── guardrails/    # SQL safety checks (later phase)
├── prompts/       # additional prompt assets (later phase)
└── models/
    ├── schema_models.py     # ColumnInfo / TableInfo / DatabaseSchema
    └── schema_analysis.py   # SchemaAnalysis (agent's structured output)

data/
└── seed_database.py   # creates + seeds the SQLite database

scripts/
└── smoke_test_agent.py   # standalone live-agent smoke test

tests/
├── test_schema_inspector.py
├── test_schema_tool.py
├── test_schema_analysis.py
└── test_agent.py
```

## Phase 2 limitations

- No SQL generation, validation, or execution.
- No retry/correction loops.
- No Streamlit chat experience (only the Phase 1 schema-viewer placeholder).
- The agent's judgment on "supported" / "clarification_needed" depends on
  the live Gemini model; the pytest suite only checks wiring and structured
  models, not LLM judgment quality.
