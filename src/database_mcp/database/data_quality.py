from psycopg import sql
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.query import resolve_limit


def validate_columns(
    conn,
    schema: str,
    table: str,
    columns: list[str],
) -> None:
    """Validate table accessibility and selected columns."""

    if not columns:
        raise ValueError("At least one column is required.")

    if len(columns) != len(set(columns)):
        raise ValueError("Column names must be unique.")

    if schema.lower() == "information_schema" or schema.lower().startswith("pg_"):
        raise ValueError("System schemas are not allowed.")

    query = """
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
    """

    rows = conn.execute(query, (schema, table)).fetchall()

    accessible_columns = {
        row["column_name"] for row in rows
    }

    if not accessible_columns:
        raise ValueError(
            f"Table '{schema}.{table}' not found or inaccessible."
        )

    if not set(columns).issubset(accessible_columns):
        raise ValueError(
            "One or more columns are invalid or inaccessible."
        )


def detect_duplicates(
    pool: ConnectionPool,
    settings: Settings,
    table: str,
    columns: list[str],
    schema: str = "public",
    limit: int | None = None,
) -> dict:
    """Detect duplicate groups using selected table columns."""

    limit = resolve_limit(settings, limit)

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
            )

            validate_columns(
                conn,
                schema,
                table,
                columns,
            )

            relation = sql.Identifier(schema, table)

            selected_columns = sql.SQL(", ").join(
                sql.Identifier(column)
                for column in columns
            )

            count_alias = "_mcp_occurrences"

            while count_alias in columns:
                count_alias += "_"

            grouped_query = sql.SQL("""
                SELECT {}, COUNT(*) AS {}
                FROM {}
                GROUP BY {}
                HAVING COUNT(*) > 1
            """).format(
                selected_columns,
                sql.Identifier(count_alias),
                relation,
                selected_columns,
            )

            summary_query = sql.SQL("""
                SELECT
                    COUNT(*) AS duplicate_groups,
                    COALESCE(SUM({}), 0)::bigint
                        AS affected_rows,
                    COALESCE(SUM({} - 1), 0)::bigint
                        AS excess_duplicate_rows
                FROM ({}) AS duplicate_data
            """).format(
                sql.Identifier(count_alias),
                sql.Identifier(count_alias),
                grouped_query,
            )

            summary = conn.execute(
                summary_query
            ).fetchone()

            sample_query = sql.SQL("""
                {}
                ORDER BY {} DESC
                LIMIT %s
            """).format(
                grouped_query,
                sql.Identifier(count_alias),
            )

            rows = conn.execute(
                sample_query,
                (limit,),
            ).fetchall()

    groups = [
        {
            "values": {
                column: row[column]
                for column in columns
            },
            "occurrences": row[count_alias],
        }
        for row in rows
    ]

    return {
        "schema": schema,
        "table": table,
        "columns": columns,
        **summary,
        "groups": groups,
        "returned_groups": len(groups),
        "limit": limit,
        "truncated": summary["duplicate_groups"] > limit,
    }