from psycopg import sql
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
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
        raise ValueError(
            f"Limit must be between 1 and {settings.query_max_rows}."
        )

    return limit

def preview_table(
    pool: ConnectionPool,
    settings: Settings,
    table: str,
    schema: str = "public",
    limit: int | None = None,
) -> dict:
    """Preview authorized columns from an accessible table."""

    if limit is None:
        limit = settings.query_default_limit

    if not 1 <= limit <= settings.query_max_rows:
        raise ValueError(
            f"Limit must be between 1 and {settings.query_max_rows}."
        )

    if (
        schema.lower() == "information_schema"
        or schema.lower().startswith("pg_")
    ):
        raise ValueError(
            "System schema previews are not allowed."
        )
    
    column_query = """
        SELECT a.attname AS column_name
        FROM pg_catalog.pg_attribute a
        JOIN pg_catalog.pg_class c
            ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace
        WHERE n.nspname = %s
          AND c.relname = %s
          AND c.relkind IN ('r', 'p')
          AND a.attnum > 0
          AND NOT a.attisdropped
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_column_privilege(c.oid, a.attnum, 'SELECT')
        ORDER BY a.attnum
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            accessible_columns = conn.execute(
                column_query,
                (schema, table),
            ).fetchall()

            if not accessible_columns:
                raise ValueError(
                    f"Table '{schema}.{table}' not found or inaccessible."
                )

            columns = [
                row["column_name"]
                for row in accessible_columns
            ]

            query = sql.SQL(
                "SELECT {} FROM {}.{} LIMIT %s"
            ).format(
                sql.SQL(", ").join(
                    sql.Identifier(column)
                    for column in columns
                ),
                sql.Identifier(schema),
                sql.Identifier(table),
            )

            rows = conn.execute(
                query,
                (limit,),
            ).fetchall()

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
) -> dict:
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
    pool: ConnectionPool,
    settings: Settings,
    query: str,
    limit: int | None = None,
) -> dict:
    """Execute a validated read-only SQL query."""

    if limit is None:
        limit = settings.query_default_limit

    if not 1 <= limit <= settings.query_max_rows:
        raise ValueError(
            f"Limit must be between 1 and {settings.query_max_rows}."
        )

    statement = validate_sql(
        query,
        max_length=settings.query_max_length,
    )

    normalized_query = statement.sql(dialect="postgres")

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            with conn.cursor(name="mcp_query_cursor") as cursor:
                cursor.execute(normalized_query)

                rows = cursor.fetchmany(limit + 1)

                columns = [
                    column.name for column in cursor.description
                ]

    truncated = len(rows) > limit
    rows = rows[:limit]

    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "limit": limit,
        "truncated": truncated,
    }