"""Dynamic database schema inspection.

Reads table, column, primary key, and foreign key metadata directly from a
live SQLAlchemy engine via reflection. Nothing about the schema is
hardcoded, so this module works against any database the engine points to,
not just the bundled e-commerce sample.
"""

from __future__ import annotations

from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from src.models.schema_models import ColumnInfo, DatabaseSchema, ForeignKeyInfo, TableInfo


def get_table_names(engine: Engine) -> list[str]:
    """Return all table names visible to the engine."""
    return inspect(engine).get_table_names()


def get_table_info(engine: Engine, table_name: str) -> TableInfo:
    """Inspect a single table and return its columns, primary key, and foreign keys."""
    inspector = inspect(engine)

    primary_key = inspector.get_pk_constraint(table_name).get("constrained_columns", [])

    columns = [
        ColumnInfo(
            name=column["name"],
            type=str(column["type"]),
            nullable=column["nullable"],
            primary_key=column["name"] in primary_key,
        )
        for column in inspector.get_columns(table_name)
    ]

    foreign_keys = [
        ForeignKeyInfo(
            column=fk["constrained_columns"][0],
            references_table=fk["referred_table"],
            references_column=fk["referred_columns"][0],
        )
        for fk in inspector.get_foreign_keys(table_name)
    ]

    return TableInfo(
        name=table_name,
        columns=columns,
        primary_key=primary_key,
        foreign_keys=foreign_keys,
    )


def get_database_schema(engine: Engine) -> DatabaseSchema:
    """Inspect every table in the database and return the full schema."""
    tables = {name: get_table_info(engine, name) for name in get_table_names(engine)}
    return DatabaseSchema(tables=tables)
