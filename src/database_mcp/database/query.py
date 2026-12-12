from psycopg import sql

from database_mcp.config import Settings
from database_mcp.contracts import DatabasePool, PreviewResult, QueryResult, Row
from database_mcp.database.budget import bounded_rows
from database_mcp.database.columns import accessible_columns
from database_mcp.security.sql_validator import (
    QueryValidationError,
    validate_sql,
)


def resolve_limit(
    settings: Settings,
    limit: int | None,
) -> int:
    """Resolve and validate the requested result limit."""

    if limit is None:
        limit = settings.query_default_limit

    if not 1 <= limit <= settings.query_max_rows:
        raise ValueError(f"Limit must be between 1 and {settings.query_max_rows}.")

    return limit


def preview_table(
    pool: DatabasePool,
    settings: Settings,
    table: str,
    schema: str = "public",
    limit: int | None = None,
) -> PreviewResult:
    """Preview authorized columns from an accessible table."""

    limit = resolve_limit(settings, limit)

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            columns = [row["column_name"] for row in accessible_columns(conn, schema, table)]

            query = sql.SQL("SELECT {} FROM {}.{} LIMIT %s").format(
                sql.SQL(", ").join(sql.Identifier(column) for column in columns),
                sql.Identifier(schema),
                sql.Identifier(table),
            )

            _, rows, _ = bounded_rows(conn, settings, query, (limit,))

    return {
        "schema": schema,
        "table": table,
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "limit": limit,
    }


def validate_query(
    settings: Settings,
    query: str,
) -> Row:
    """Validate SQL against the configured query security policy."""

    try:
        statement = validate_sql(
            query,
            max_length=settings.query_max_length,
        )
    except QueryValidationError as exc:
        return {
            "valid": False,
            "error": str(exc),
        }

    return {
        "valid": True,
        "query_type": type(statement).__name__,
        "normalized_query": statement.sql(dialect="postgres"),
        "error": None,
    }


def execute_query(
    pool: DatabasePool,
    settings: Settings,
    query: str,
    limit: int | None = None,
) -> QueryResult:
    """Execute a validated read-only SQL query."""

    limit = resolve_limit(settings, limit)

    statement = validate_sql(
        query,
        max_length=settings.query_max_length,
    )

    normalized_query = statement.sql(dialect="postgres")

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            limited = sql.SQL("SELECT * FROM ({}) q LIMIT {}").format(
                sql.SQL(normalized_query), sql.Literal(limit + 1)
            )
            columns, rows, truncated = bounded_rows(conn, settings, limited, max_rows=limit)

    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "limit": limit,
        "truncated": truncated,
    }
