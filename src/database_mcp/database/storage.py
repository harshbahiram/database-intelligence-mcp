from psycopg_pool import ConnectionPool

from database_mcp.analyzers.storage import (
    analyze_storage,
    format_bytes,
    storage_percentage,
    summarize_schema_storage,
    summarize_storage,
)
from database_mcp.config import Settings
from database_mcp.database.query import resolve_limit


def get_database_size(
    pool: ConnectionPool,
    settings: Settings,
    schema: str | None = None,
    limit: int | None = None,
) -> dict:
    """Analyze accessible PostgreSQL physical storage."""

    limit = resolve_limit(settings, limit)

    if schema is not None and (
        schema.lower() == "information_schema"
        or schema.lower().startswith("pg_")
    ):
        raise ValueError("System schemas are not allowed.")

    database_query = """
        SELECT
            current_database() AS database,
            pg_database_size(current_database())
                AS database_size_bytes
    """

    storage_query = """
        SELECT
            n.nspname AS schema,
            c.relname AS table,

            pg_relation_size(c.oid)
                AS main_relation_size_bytes,

            pg_table_size(c.oid)
                AS table_size_bytes,

            pg_indexes_size(c.oid)
                AS index_size_bytes,

            pg_total_relation_size(c.oid)
                AS total_size_bytes,

            CASE
                WHEN c.reltoastrelid = 0 THEN 0
                ELSE pg_total_relation_size(c.reltoastrelid)
            END AS toast_size_bytes

        FROM pg_catalog.pg_class c

        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace

        WHERE c.relkind = 'r'
          AND c.relpersistence IN ('p', 'u')
          AND n.nspname <> 'information_schema'
          AND LEFT(n.nspname, 3) <> 'pg_'

          AND (
              %s::text IS NULL
              OR n.nspname = %s
          )

          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_table_privilege(c.oid, 'SELECT')

        ORDER BY
            total_size_bytes DESC,
            n.nspname,
            c.relname
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                "SET TRANSACTION ISOLATION LEVEL "
                "REPEATABLE READ, READ ONLY"
            )

            database = conn.execute(
                database_query,
            ).fetchone()

            tables = conn.execute(
                storage_query,
                (schema, schema),
            ).fetchall()

    summary = summarize_storage(tables)

    database_bytes = database["database_size_bytes"]

    largest_tables = []

    for table in tables[:limit]:
        largest_tables.append({
            **table,
            "table_size": format_bytes(
                table["table_size_bytes"]
            ),
            "index_size": format_bytes(
                table["index_size_bytes"]
            ),
            "toast_size": format_bytes(
                table["toast_size_bytes"]
            ),
            "total_size": format_bytes(
                table["total_size_bytes"]
            ),
            "storage_percentage": storage_percentage(
                table["total_size_bytes"],
                summary["total_size_bytes"],
            ),
        })

    findings = analyze_storage(tables)

    return {
        "database": database["database"],
        "schema": schema,
        "database_size_bytes": database_bytes,
        "database_size": format_bytes(database_bytes),
        "analyzed_storage_percentage": storage_percentage(
            summary["total_size_bytes"],
            database_bytes,
        ),
        "summary": summary,
        "schemas": summarize_schema_storage(tables),
        "largest_tables": largest_tables,
        "returned_tables": len(largest_tables),
        "limit": limit,
        "truncated": len(tables) > limit,
        "finding_count": len(findings),
        "findings": findings[:limit],
        "findings_truncated": len(findings) > limit,
        "note": (
            "Storage summaries include accessible physical "
            "ordinary tables, including partition leaves. "
            "TOAST storage is already included in table size. "
            "Database size includes additional system and "
            "inaccessible storage. Physical sizes may change "
            "during analysis."
        ),
    }