from datetime import UTC, datetime

from psycopg_pool import ConnectionPool

from database_mcp.analyzers.storage import format_bytes
from database_mcp.database.health import get_database_health


def get_database_overview(pool: ConnectionPool) -> dict:
    """Retrieve database information and accessible schema statistics."""

    database_query = """
        SELECT
            current_database() AS database,
            current_setting('server_version') AS version,
            current_setting('transaction_read_only') = 'on'
                AS read_only,
            pg_database_size(current_database())
                AS size_bytes
    """

    schema_query = """
        SELECT
            n.nspname AS schema,

            COUNT(c.oid) FILTER (
                WHERE c.relkind IN ('r', 'p')
            ) AS table_count,

            COUNT(c.oid) FILTER (
                WHERE c.relkind = 'v'
            ) AS view_count,

            COUNT(c.oid) FILTER (
                WHERE c.relkind = 'm'
            ) AS materialized_view_count

        FROM pg_catalog.pg_namespace n

        LEFT JOIN pg_catalog.pg_class c
            ON c.relnamespace = n.oid
            AND c.relkind IN ('r', 'p', 'v', 'm')
            AND c.relpersistence IN ('p', 'u')
            AND has_table_privilege(c.oid, 'SELECT')

        WHERE n.nspname <> 'information_schema'
          AND LEFT(n.nspname, 3) <> 'pg_'
          AND has_schema_privilege(n.oid, 'USAGE')

        GROUP BY n.nspname

        ORDER BY n.nspname
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                "SET TRANSACTION ISOLATION LEVEL "
                "REPEATABLE READ, READ ONLY"
            )

            database = conn.execute(
                database_query
            ).fetchone()

            schemas = conn.execute(
                schema_query
            ).fetchall()

    health = get_database_health(pool)

    return {
        "database": database["database"],
        "engine": "PostgreSQL",
        "version": database["version"],
        "read_only": database["read_only"],
        "size_bytes": database["size_bytes"],
        "size": format_bytes(database["size_bytes"]),
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": {
            "schema_count": len(schemas),
            "table_count": sum(
                item["table_count"]
                for item in schemas
            ),
            "view_count": sum(
                item["view_count"]
                for item in schemas
            ),
            "materialized_view_count": sum(
                item["materialized_view_count"]
                for item in schemas
            ),
        },
        "schemas": schemas,
        "health": {
            "status": health["health"]["status"],
            "finding_count": health["health"]["finding_count"],
            "uptime_seconds": health["uptime_seconds"],
        },
        "note": (
            "Object counts include accessible relations "
            "with table-level SELECT permission. "
            "Database size includes inaccessible objects. "
            "Health statistics are collected separately."
        ),
    }