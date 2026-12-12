from psycopg import sql

from database_mcp.analyzers.storage import (
    analyze_storage,
    format_bytes,
    storage_percentage,
    summarize_schema_storage,
    summarize_storage,
)
from database_mcp.config import Settings
from database_mcp.contracts import DatabasePool, Row, required_row
from database_mcp.database.query import resolve_limit
from database_mcp.security.schema import validate_schema_name


def get_database_size(
    pool: DatabasePool,
    settings: Settings,
    schema: str | None = None,
    limit: int | None = None,
) -> Row:
    """Analyze accessible PostgreSQL physical storage."""

    limit = resolve_limit(settings, limit)

    if schema is not None:
        validate_schema_name(schema)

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

    """

    observations = sql.SQL("""
        WITH sizes AS MATERIALIZED ({}), schemas AS (
            SELECT schema, count(*) AS table_count,
                   sum(table_size_bytes)::bigint AS table_size_bytes,
                   sum(index_size_bytes)::bigint AS index_size_bytes,
                   sum(toast_size_bytes)::bigint AS toast_size_bytes,
                   sum(total_size_bytes)::bigint AS total_size_bytes
            FROM sizes GROUP BY schema
        ), ranked AS (
            SELECT sizes.*, row_number() OVER (
                ORDER BY total_size_bytes DESC, schema, "table"
            ) AS position FROM sizes
        )
        SELECT 0 AS position, to_jsonb(schemas) AS item FROM schemas
        UNION ALL
        SELECT position, to_jsonb(ranked) - 'position' FROM ranked
        WHERE position <= %s OR total_size_bytes >= 1048576
        ORDER BY position
    """).format(sql.SQL(storage_query))

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            database = required_row(conn.execute(database_query))
            totals = []
            tables = []
            findings: list[Row] = []
            finding_count = 0
            total_bytes = 0
            with conn.cursor() as cursor:
                for observation in cursor.stream(observations, (schema, schema, limit)):
                    item = observation["item"]
                    position = observation["position"]
                    if position == 0:
                        totals.append(item)
                        total_bytes += item["total_size_bytes"]
                        continue
                    if position <= limit:
                        tables.append(item)
                    entries = analyze_storage([item], total_bytes)
                    finding_count += len(entries)
                    findings.extend(entries[: limit - len(findings)])

    summary = summarize_storage(totals)
    schemas = summarize_schema_storage(totals)

    database_bytes = database["database_size_bytes"]

    largest_tables = []

    for table in tables:
        largest_tables.append(
            {
                **table,
                "table_size": format_bytes(table["table_size_bytes"]),
                "index_size": format_bytes(table["index_size_bytes"]),
                "toast_size": format_bytes(table["toast_size_bytes"]),
                "total_size": format_bytes(table["total_size_bytes"]),
                "storage_percentage": storage_percentage(
                    table["total_size_bytes"],
                    summary["total_size_bytes"],
                ),
            }
        )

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
        "schemas": schemas,
        "largest_tables": largest_tables,
        "returned_tables": len(largest_tables),
        "limit": limit,
        "truncated": summary["table_count"] > limit,
        "finding_count": finding_count,
        "findings": findings,
        "findings_truncated": finding_count > limit,
        "note": (
            "Storage summaries include accessible physical "
            "ordinary tables, including partition leaves. "
            "TOAST storage is already included in table size. "
            "Database size includes additional system and "
            "inaccessible storage. Physical sizes may change "
            "during analysis."
        ),
    }
