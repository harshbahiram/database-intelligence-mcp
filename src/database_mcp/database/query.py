from psycopg import sql
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings


def preview_table(
    pool: ConnectionPool,
    settings: Settings,
    table: str,
    schema: str = "public",
    limit: int | None = None,
) -> dict:
    """Retrieve a limited sample of records from an accessible table."""

    if limit is None:
        limit = settings.query_default_limit

    if not 1 <= limit <= settings.query_max_rows:
        raise ValueError(f"Limit must be between 1 and {settings.query_max_rows}.")

    table_check = """
        SELECT c.oid
        FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace
        WHERE n.nspname = %s
          AND c.relname = %s
          AND c.relkind IN ('r', 'p')
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_table_privilege(c.oid, 'SELECT')
    """

    query = sql.SQL("SELECT * FROM {}.{} LIMIT %s").format(
        sql.Identifier(schema),
        sql.Identifier(table),
    )

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            existing_table = conn.execute(
                table_check,
                (schema, table),
            ).fetchone()

            if existing_table is None:
                raise ValueError(f"Table '{schema}.{table}' not found or inaccessible.")

            cursor = conn.execute(query, (limit,))
            rows = cursor.fetchall()
            columns = [column.name for column in cursor.description]

    return {
        "schema": schema,
        "table": table,
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "limit": limit,
    }
