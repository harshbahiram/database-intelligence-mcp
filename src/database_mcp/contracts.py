"""Structured MCP outputs. SQL result values depend on the inspected database."""

from typing import Any

from psycopg import Connection, Cursor
from psycopg_pool import ConnectionPool
from typing_extensions import TypedDict

Row = dict[str, Any]
DatabasePool = ConnectionPool[Connection[Row]]


def required_row(cursor: Cursor[Row]) -> Row:
    """Read a singleton query that PostgreSQL must return (e.g. an aggregate)."""
    row = cursor.fetchone()
    if row is None:
        raise RuntimeError("Missing database result.")
    return row


class QueryResult(TypedDict):
    columns: list[str]
    rows: list[Row]
    row_count: int
    limit: int
    truncated: bool


class PreviewResult(TypedDict):
    schema: str
    table: str
    columns: list[str]
    rows: list[Row]
    row_count: int
    limit: int


class TableDescription(TypedDict):
    schema: str
    table: str
    columns: list[Row]
    constraints: list[Row]


class ExplainResult(TypedDict):
    query: str
    analyzed: bool
    startup_cost: float
    total_cost: float
    estimated_rows: int
    estimated_row_width: int
    plan: Row
    analysis: Row


class AuditResult(TypedDict):
    report_type: str
    generated_at: str
    database: str
    schema: str
    scope_status: str
    status: str
    duration_ms: float
    summary: Row
    requested_sections: list[str]
    available_sections: list[str]
    max_tables: int
    limit: int
    sections: dict[str, Row]
    errors: list[Row]
    note: str
