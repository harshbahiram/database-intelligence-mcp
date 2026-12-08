from psycopg_pool import ConnectionPool

from database_mcp.analyzers.maintenance import (
    analyze_table_maintenance as analyze_metrics,
)
from database_mcp.analyzers.maintenance import (
    summarize_maintenance,
)
from database_mcp.config import Settings
from database_mcp.database.query import resolve_limit


def analyze_table_maintenance(
    pool: ConnectionPool,
    settings: Settings,
    schema: str = "public",
    table: str | None = None,
    limit: int | None = None,
) -> dict:
    """Analyze maintenance statistics for accessible tables."""

    limit = resolve_limit(settings, limit)

    if (
        schema.lower() == "information_schema"
        or schema.lower().startswith("pg_")
    ):
        raise ValueError("System schemas are not allowed.")

    configuration_query = """
        SELECT
            current_setting('autovacuum') = 'on'
                AS autovacuum_enabled,

            current_setting(
                'autovacuum_vacuum_threshold'
            )::integer AS vacuum_threshold,

            current_setting(
                'autovacuum_vacuum_scale_factor'
            )::double precision AS vacuum_scale_factor,

            current_setting(
                'autovacuum_analyze_threshold'
            )::integer AS analyze_threshold,

            current_setting(
                'autovacuum_analyze_scale_factor'
            )::double precision AS analyze_scale_factor
    """

    maintenance_query = """
        SELECT
            s.schemaname AS schema,
            s.relname AS table,

            s.n_live_tup AS live_tuples,
            s.n_dead_tup AS dead_tuples,

            s.n_mod_since_analyze
                AS modified_since_analyze,

            s.n_ins_since_vacuum
                AS inserted_since_vacuum,

            s.last_vacuum::text AS last_vacuum,
            s.last_autovacuum::text AS last_autovacuum,
            s.last_analyze::text AS last_analyze,
            s.last_autoanalyze::text AS last_autoanalyze,

            s.vacuum_count,
            s.autovacuum_count,
            s.analyze_count,
            s.autoanalyze_count

        FROM pg_catalog.pg_stat_user_tables s

        JOIN pg_catalog.pg_class c
            ON c.oid = s.relid

        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace

        WHERE s.schemaname = %s
          AND (%s::text IS NULL OR s.relname = %s)
          AND c.relkind = 'r'
          AND c.relpersistence IN ('p', 'u')
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_table_privilege(c.oid, 'SELECT')

        ORDER BY s.relname
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            configuration = conn.execute(
                configuration_query
            ).fetchone()

            tables = conn.execute(
                maintenance_query,
                (schema, table, table),
            ).fetchall()

    if table is not None and not tables:
        raise ValueError(
            f"Table '{schema}.{table}' not found or inaccessible."
        )

    for item in tables:
        item["maintenance"] = analyze_metrics(item)

    status_order = {
        "warning": 0,
        "review": 1,
        "healthy": 2,
    }

    tables.sort(
        key=lambda item: (
            status_order[item["maintenance"]["status"]],
            -item["dead_tuples"],
            item["table"],
        ),
    )

    findings = []

    if not configuration["autovacuum_enabled"]:
        findings.append({
            "type": "autovacuum_disabled",
            "severity": "warning",
            "message": "Global autovacuum is disabled.",
            "recommendation": (
                "Review the database maintenance strategy "
                "with a database administrator."
            ),
        })

    return {
        "schema": schema,
        "table": table,
        "configuration": configuration,
        "summary": summarize_maintenance(tables),
        "tables": tables[:limit],
        "returned_tables": len(tables[:limit]),
        "limit": limit,
        "truncated": len(tables) > limit,
        "configuration_findings": findings,
        "note": (
            "Tuple counts are estimates. Maintenance history "
            "may be unavailable after statistics resets. "
            "Global autovacuum settings may be overridden "
            "at table level. Recommendations are advisory. "
            "No maintenance commands have been executed."
        ),
    }