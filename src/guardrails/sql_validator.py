"""SQL safety guardrails built on SQLGlot.

Every query an LLM produces passes through `validate_sql` before it is
allowed anywhere near the database. The checks are structural (parsed AST),
not regex-based, so tricks like comments, casing, or stacked statements do
not slip through.

Rules enforced:
- The SQL must parse in the SQLite dialect.
- Exactly one statement.
- The statement must be a read-only query (SELECT, WITH ... SELECT, or a
  UNION / INTERSECT / EXCEPT of selects).
- No write, DDL, transaction, PRAGMA, or ATTACH nodes anywhere in the tree.
- No denied functions (e.g. load_extension).
- Every referenced table must exist in the live schema.
- A LIMIT is always present and never exceeds `max_rows`.
"""

from __future__ import annotations

import logging

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from src.models.sql_models import SQLValidationResult

SQL_DIALECT = "sqlite"
DEFAULT_MAX_ROWS = 200

FORBIDDEN_NODE_TYPES: tuple[type[exp.Expression], ...] = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.TruncateTable,
    exp.Command,
    exp.Pragma,
    exp.Attach,
    exp.Detach,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
    exp.Set,
    exp.Use,
    exp.Grant,
    exp.Copy,
    exp.Analyze,
)

DENIED_FUNCTION_NAMES = frozenset({"load_extension", "readfile", "writefile", "edit"})

# SQLGlot logs a warning when it falls back to parsing as a generic Command.
# We reject those statements explicitly, so the warning is just noise.
logging.getLogger("sqlglot").setLevel(logging.ERROR)


def parse_single_statement(sql: str) -> tuple[exp.Expression | None, list[str]]:
    """Parse SQL and return the single statement, or errors explaining why not."""
    if not sql or not sql.strip():
        return None, ["SQL query is empty."]

    try:
        statements = [s for s in sqlglot.parse(sql, read=SQL_DIALECT) if s is not None]
    except ParseError as exc:
        return None, [f"SQL could not be parsed: {exc}"]

    if not statements:
        return None, ["SQL query is empty."]
    if len(statements) > 1:
        return None, ["Only a single SQL statement is allowed."]
    return statements[0], []


def find_forbidden_operations(statement: exp.Expression) -> list[str]:
    """Return errors for any non-read-only operation found in the statement."""
    errors: list[str] = []

    if not isinstance(statement, (exp.Select, exp.SetOperation)):
        errors.append(
            f"Only read-only SELECT queries are allowed, got {statement.key.upper()}."
        )

    found_operations = {
        node.key.upper() for node in statement.walk() if isinstance(node, FORBIDDEN_NODE_TYPES)
    }
    for operation in sorted(found_operations):
        errors.append(f"Forbidden operation in query: {operation}.")

    for function in statement.find_all(exp.Func):
        function_name = function.name.lower() if function.name else ""
        if function_name in DENIED_FUNCTION_NAMES:
            errors.append(f"Function '{function_name}' is not allowed.")

    return errors


def get_referenced_tables(statement: exp.Expression) -> list[str]:
    """Return the real table names a statement reads from, excluding CTE aliases."""
    cte_names = {cte.alias_or_name.lower() for cte in statement.find_all(exp.CTE)}
    table_names = {
        table.name
        for table in statement.find_all(exp.Table)
        if table.name and table.name.lower() not in cte_names
    }
    return sorted(table_names)


def find_unknown_tables(referenced_tables: list[str], known_tables: set[str]) -> list[str]:
    """Return errors for referenced tables that do not exist in the schema."""
    known_lower = {name.lower() for name in known_tables}
    return [
        f"Unknown table '{name}'. Available tables: {', '.join(sorted(known_tables))}."
        for name in referenced_tables
        if name.lower() not in known_lower
    ]


def enforce_row_limit(statement: exp.Query, max_rows: int) -> exp.Query:
    """Add a LIMIT if missing, or lower an integer LIMIT that exceeds `max_rows`."""
    limit_node = statement.args.get("limit")
    if limit_node is None:
        return statement.limit(max_rows)

    limit_value = limit_node.expression
    if isinstance(limit_value, exp.Literal) and limit_value.is_int:
        if int(limit_value.this) > max_rows:
            return statement.limit(max_rows)
        return statement

    # Non-literal LIMIT expressions are replaced with the safe cap.
    return statement.limit(max_rows)


def validate_sql(
    sql: str,
    known_tables: set[str],
    max_rows: int = DEFAULT_MAX_ROWS,
) -> SQLValidationResult:
    """Run every guardrail on `sql` and return a structured verdict."""
    statement, errors = parse_single_statement(sql)
    if statement is None:
        return SQLValidationResult(is_valid=False, original_sql=sql, errors=errors)

    errors = find_forbidden_operations(statement)
    referenced_tables = get_referenced_tables(statement)
    errors.extend(find_unknown_tables(referenced_tables, known_tables))

    if errors:
        return SQLValidationResult(
            is_valid=False,
            original_sql=sql,
            referenced_tables=referenced_tables,
            errors=errors,
        )

    limited_statement = enforce_row_limit(statement, max_rows)
    return SQLValidationResult(
        is_valid=True,
        original_sql=sql,
        safe_sql=limited_statement.sql(dialect=SQL_DIALECT, pretty=True),
        referenced_tables=referenced_tables,
    )
