from psycopg import sql
from psycopg_pool import ConnectionPool
from database_mcp.analyzers.execution_plan import analyze_execution_plan
from database_mcp.config import Settings
from database_mcp.security.sql_validator import validate_sql
from database_mcp.analyzers.index_usage import (
    classify_index_usage,
    summarize_index_usage,
)
from database_mcp.analyzers.foreign_keys import (
    find_missing_foreign_key_indexes,
)
from database_mcp.database.schema import get_relationships
from database_mcp.analyzers.index_recommendations import (
    find_redundant_indexes,
    recommend_missing_indexes,
    recommend_unused_indexes,
)


def explain_query(
    pool: ConnectionPool,
    settings: Settings,
    query: str,
) -> dict:
    """Retrieve the estimated PostgreSQL query execution plan."""

    statement = validate_sql(
        query,
        max_length=settings.query_max_length,
    )

    normalized_query = statement.sql(dialect="postgres")

    explain_statement = sql.SQL("EXPLAIN (FORMAT JSON, COSTS TRUE, ANALYZE FALSE) {}").format(
        sql.SQL(normalized_query)
    )

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            result = conn.execute(explain_statement).fetchone()

    plan = result["QUERY PLAN"][0]["Plan"]

    return {
        "query": normalized_query,
        "analyzed": False,
        "startup_cost": plan["Startup Cost"],
        "total_cost": plan["Total Cost"],
        "estimated_rows": plan["Plan Rows"],
        "estimated_row_width": plan["Plan Width"],
        "plan": plan,
        "analysis": analyze_execution_plan(plan),
    }


def analyze_indexes(
    pool: ConnectionPool,
    schema: str = "public",
    table: str | None = None,
) -> list[dict]:
    """Retrieve index metadata and usage statistics."""

    query = """
        SELECT
            ns.nspname AS schema,
            tbl.relname AS table,
            idx.relname AS index_name,
            am.amname AS index_type,
            i.indisprimary AS is_primary,
            i.indisunique AS is_unique,
            i.indisvalid AS is_valid,
            i.indisready AS is_ready,
            i.indpred IS NOT NULL AS is_partial,
            i.indexprs IS NOT NULL AS is_expression,
            EXISTS (
                SELECT 1
                FROM pg_catalog.pg_constraint con
                WHERE con.conindid = idx.oid
                  AND con.contype IN ('p', 'u', 'x')
            ) AS supports_constraint,
            pg_relation_size(idx.oid) AS size_bytes,
            pg_get_indexdef(idx.oid) AS definition,
            pg_get_expr(i.indpred, i.indrelid) AS predicate,
            stats.idx_scan AS index_scans,
            stats.idx_tup_read AS tuples_read,
            stats.idx_tup_fetch AS tuples_fetched,
            ARRAY(
                SELECT a.attname::text
                FROM unnest(i.indkey) WITH ORDINALITY
                    AS k(attnum, position)
                LEFT JOIN pg_catalog.pg_attribute a
                    ON a.attrelid = i.indrelid
                   AND a.attnum = k.attnum
                WHERE k.position <= i.indnkeyatts
                ORDER BY k.position
            ) AS key_column_names,
            ARRAY(
                SELECT pg_get_indexdef(idx.oid, pos, TRUE)
                FROM generate_series(
                    1, i.indnkeyatts
                ) AS pos
                ORDER BY pos
            ) AS key_columns,
            ARRAY(
                SELECT pg_get_indexdef(idx.oid, pos, TRUE)
                FROM generate_series(
                    i.indnkeyatts + 1, i.indnatts
                ) AS pos
                ORDER BY pos
            ) AS included_columns
        FROM pg_catalog.pg_index i
        JOIN pg_catalog.pg_class tbl
            ON tbl.oid = i.indrelid
        JOIN pg_catalog.pg_class idx
            ON idx.oid = i.indexrelid
        JOIN pg_catalog.pg_namespace ns
            ON ns.oid = tbl.relnamespace
        JOIN pg_catalog.pg_am am
            ON am.oid = idx.relam
        LEFT JOIN pg_catalog.pg_stat_user_indexes stats
            ON stats.indexrelid = idx.oid
        WHERE ns.nspname = %s
          AND (%s::text IS NULL OR tbl.relname = %s)
          AND tbl.relkind IN ('r', 'p')
          AND has_schema_privilege(ns.oid, 'USAGE')
          AND has_table_privilege(tbl.oid, 'SELECT')
        ORDER BY tbl.relname, idx.relname
    """

    with pool.connection() as conn:
        indexes = conn.execute(
            query,
            (schema, table, table),
        ).fetchall()

    for index in indexes:
        index["usage_status"] = classify_index_usage(index)

    return indexes


def get_index_usage_summary(
    pool: ConnectionPool,
    schema: str = "public",
    table: str | None = None,
) -> dict:
    """Summarize index usage for accessible tables."""

    indexes = analyze_indexes(pool, schema, table)

    query = """
        SELECT stats_reset::text AS stats_reset
        FROM pg_catalog.pg_stat_database
        WHERE datname = current_database()
    """

    with pool.connection() as conn:
        result = conn.execute(query).fetchone()

    return {
        "schema": schema,
        "table": table,
        "stats_reset": (result["stats_reset"] if result else None),
        "summary": summarize_index_usage(indexes),
        "indexes": indexes,
        "note": (
            "Zero recorded scans do not prove an index is unnecessary. "
            "Review workload history and constraints before removal."
        ),
    }

def detect_missing_foreign_key_indexes(
    pool: ConnectionPool,
    schema: str = "public",
) -> dict:
    """Detect foreign keys without suitable supporting indexes."""

    relationships = get_relationships(pool, schema)
    indexes = analyze_indexes(pool, schema)

    findings = find_missing_foreign_key_indexes(
        relationships,
        indexes,
    )

    return {
        "schema": schema,
        "total_foreign_keys": len(relationships),
        "covered_foreign_keys": (
            len(relationships) - len(findings)
        ),
        "missing_indexes": len(findings),
        "findings": findings,
    }

def recommend_indexes(
    pool: ConnectionPool,
    schema: str = "public",
) -> dict:
    """Generate database index optimization recommendations."""

    relationships = get_relationships(pool, schema)
    indexes = analyze_indexes(pool, schema)

    missing_findings = find_missing_foreign_key_indexes(
        relationships,
        indexes,
    )

    missing_recommendations = recommend_missing_indexes(
        missing_findings,
    )

    redundant_recommendations = find_redundant_indexes(
        indexes,
    )

    unused_recommendations = recommend_unused_indexes(
        indexes,
    )

    recommendations = (
        missing_recommendations
        + redundant_recommendations
        + unused_recommendations
    )

    return {
        "schema": schema,
        "summary": {
            "total_indexes": len(indexes),
            "total_foreign_keys": len(relationships),
            "missing_index_recommendations": len(
                missing_recommendations
            ),
            "redundant_index_candidates": len(
                redundant_recommendations
            ),
            "unused_index_candidates": len(
                unused_recommendations
            ),
            "total_recommendations": len(recommendations),
        },
        "recommendations": recommendations,
        "note": (
            "Recommendations are advisory. Validate them against "
            "production workloads before applying changes. "
            "No database modifications have been performed."
        ),
    }