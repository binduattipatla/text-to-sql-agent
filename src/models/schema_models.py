"""Pydantic models describing an inspected database schema."""

from __future__ import annotations

from pydantic import BaseModel


class ColumnInfo(BaseModel):
    """Metadata for a single table column."""

    name: str
    type: str
    nullable: bool
    primary_key: bool


class ForeignKeyInfo(BaseModel):
    """A single foreign key relationship."""

    column: str
    references_table: str
    references_column: str


class TableInfo(BaseModel):
    """Metadata for a single table."""

    name: str
    columns: list[ColumnInfo]
    primary_key: list[str]
    foreign_keys: list[ForeignKeyInfo]


class DatabaseSchema(BaseModel):
    """Full schema for a database, keyed by table name."""

    tables: dict[str, TableInfo]
