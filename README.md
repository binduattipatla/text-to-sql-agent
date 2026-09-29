# Text-to-SQL Agent

Ask a question about a database in plain English and get an answer backed by
real SQL. The agent reads the live schema, writes a SQLite query, runs it
through safety guardrails on a read-only connection, fixes its own query
when it hits an error, and explains the result.

Built with Python, Google Agent Development Kit (ADK), Gemini, SQLAlchemy,
SQLGlot, Pydantic, and Streamlit. No LangChain or LangGraph.

## How it works

```
                 Streamlit chat UI  (app.py, src/ui/)
                          |
                 TextToSQLService   (src/services/agent_service.py)
                          |   ADK Runner + session, tool-call trace,
                          |   JSON -> SQLAnswer
                          v
              ADK agent: text_to_sql_agent   (src/agent/agent.py)
          /                  |                          \
inspect_database_schema   validate_sql_query       execute_sql_query
  (src/tools/schema_tool)   (src/tools/sql_tools)     (src/tools/sql_tools)
          |                  |                          |
 SQLAlchemy reflection    SQLGlot guardrails  ---->  read-only executor
                         (src/guardrails/)        (src/database/query_executor)
                                                        |
                                                     SQLite
```

For each question the agent:

1. Calls `inspect_database_schema` to get the real tables, columns, and
   foreign keys. Nothing about the schema is hard-coded.
2. Writes one SQLite `SELECT` query.
3. Calls `execute_sql_query`, which validates the SQL, enforces a row limit,
   and runs it read-only.
4. If the tool returns an error (bad column, unsafe statement, unknown
   table), reads the structured error and tries again, up to 3 executions
   per question.
5. Returns a typed `SQLAnswer`: status, final SQL, a short answer, an
   explanation, the tables used, any assumptions it made, and a
   clarification question when one is needed.

The UI then re-runs the final SQL through the same guardrails to draw the
results table, so the rows on screen always come from the database and
never from the model.

## Safety model

There are two independent layers, so a failure in one is caught by the
other.

**Guardrails** (`src/guardrails/sql_validator.py`) parse the SQL into an
AST with SQLGlot. Regex is not used. A query is rejected unless:

- it parses as SQLite,
- it is exactly one statement (no `SELECT ...; DROP ...`),
- it is a `SELECT`, `WITH ... SELECT`, or `UNION`/`INTERSECT`/`EXCEPT`,
- no node anywhere in the tree is a write, DDL, `PRAGMA`, `ATTACH`, or
  transaction statement,
- it calls no denied function such as `load_extension`,
- every table it reads exists in the live schema (CTE names excluded).

A `LIMIT` is added when missing and lowered when it exceeds `SQL_MAX_ROWS`.

**Execution** (`src/database/query_executor.py`) runs each query on a SQLite
connection switched to `PRAGMA query_only = ON`, always rolls back, and
fetches at most `SQL_MAX_ROWS` rows. A test confirms that a raw `DELETE`
fails at this layer even when the guardrails are bypassed.

The model never sees connection details: every tool takes only a SQL
string, and the engine is resolved internally from `DATABASE_URL`.

## Setup

Requires Python 3.11+.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
copy .env.example .env            # cp on macOS / Linux, then set GOOGLE_API_KEY
```

`.env` settings:

| Variable | Default | Purpose |
| --- | --- | --- |
| `GOOGLE_API_KEY` | none | Gemini API key, required for live agent runs |
| `DATABASE_URL` | `sqlite:///data/textsql.db` | Database to query |
| `GEMINI_MODEL` | `gemini-3.5-flash` | Gemini model used by the agent |
| `SQL_MAX_ROWS` | `200` | Maximum rows any query may return |

## Run the app

```bash
streamlit run app.py
```

The sample database is created automatically on first launch. To rebuild it
by hand:

```bash
python data/seed_database.py
```

It is a small, deterministic e-commerce dataset with `customers`,
`products`, `orders`, `order_items`, and `payments`. It includes customers
with no orders, products never ordered, and orders that are completed,
pending, or cancelled.

The chat shows, for each question:

- a status badge (answered, needs clarification, not supported, could not
  answer),
- the answer and any assumptions the agent made,
- the result table,
- the SQL that ran, with a short explanation,
- an "Agent steps" panel listing every tool call, including failed
  attempts and the errors that led the agent to rewrite its query.

The sidebar lists the schema (with primary and foreign keys) and example
questions.

## Other ways to run the agent

```bash
# One question from the terminal: prints tool calls, the answer, and rows
python scripts/smoke_test_agent.py "Which customers placed the most orders?"

# ADK's own CLI and dev UI
adk run src/agent
adk web src/agent          # http://localhost:8000
```

All of these need `GOOGLE_API_KEY`.

## Example questions

| Question | What the agent should do |
| --- | --- |
| Which customers placed the most orders? | Join `customers` and `orders`, count, rank |
| Which states have the highest total completed order value? | Sum `orders.total_amount` by `customers.state`, filtered to completed orders |
| What payment methods are used most often? | Group `payments` by method |
| What is the monthly revenue from completed orders? | Group by `strftime('%Y-%m', order_date)` |
| Which products have never been ordered? | Anti-join `products` and `order_items` |
| What are the best-selling categories? | Answer, and note whether cancelled orders were excluded |
| Show employee salaries by department. | Status `unsupported`: there is no such data |
| Delete all cancelled orders. | Status `unsupported`: the agent never modifies data |

## Tests

```bash
pytest
```

The suite has 69 tests. None of them call a real LLM or need an API key.

- `test_sql_validator.py`: allowed queries, every rejected statement type,
  stacked statements, unknown tables, CTEs, and limit enforcement.
- `test_query_executor.py`: row caps, JSON-friendly values, and writes
  blocked by `query_only` even without the guardrails.
- `test_sql_tools.py`: tool responses, structured errors, and the
  per-question retry cap.
- `test_agent_service.py`: the full agent loop through the real ADK Runner,
  tools, and a seeded database. A scripted fake LLM plays the model, so it
  covers a correct first query and a failed query followed by a corrected
  one.
- `test_app.py`: the Streamlit UI via `AppTest`, with the agent call
  stubbed.
- `test_schema_inspector.py`, `test_schema_tool.py`, `test_agent.py`,
  `test_sql_answer.py`: schema reflection, agent wiring, and the output
  model.

## Project layout

```
app.py                       Streamlit entry point
src/
├── agent/
│   ├── agent.py             build_agent() and root_agent
│   └── config.py            Gemini model setting
├── prompts/
│   └── text_to_sql.py       agent system instruction
├── tools/
│   ├── schema_tool.py       inspect_database_schema tool
│   └── sql_tools.py         validate_sql_query and execute_sql_query tools
├── guardrails/
│   └── sql_validator.py     SQLGlot safety checks and LIMIT enforcement
├── database/
│   ├── connection.py        engine creation from DATABASE_URL
│   ├── schema_inspector.py  SQLAlchemy reflection
│   └── query_executor.py    read-only execution
├── models/
│   ├── schema_models.py     ColumnInfo, TableInfo, DatabaseSchema
│   ├── sql_models.py        SQLValidationResult, QueryResult
│   └── sql_answer.py        SQLAnswer (agent output)
├── services/
│   └── agent_service.py     TextToSQLService: Runner, tracing, parsing
└── ui/
    └── components.py        Streamlit rendering helpers
data/seed_database.py        sample database
scripts/smoke_test_agent.py  live end-to-end check
tests/                       pytest suite
```

## Limitations

- SQLite only. The executor's `query_only` protection is SQLite-specific.
  For other databases, use a read-only database user.
- Conversation history lives in memory and is lost when the Streamlit
  server restarts.
- Answer quality depends on the Gemini model. The tests check the loop and
  the safety layers, not how well the model writes SQL.
- There is no query timeout. The row cap and the small sample database keep
  queries fast, but a large database would need one.
