from psycopg import sql
from psycopg_pool import ConnectionPool
from database_mcp.analyzers.execution_plan import analyze_execution_plan
from database_mcp.config import Settings
from database_mcp.security.sql_validator import validate_sql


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
    """Retrieve index metadata for accessible database tables."""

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
            pg_relation_size(idx.oid) AS size_bytes,
            pg_get_indexdef(idx.oid) AS definition,
            pg_get_expr(i.indpred, i.indrelid) AS predicate,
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
        WHERE ns.nspname = %s
          AND (%s::text IS NULL OR tbl.relname = %s)
          AND tbl.relkind IN ('r', 'p')
          AND has_schema_privilege(ns.oid, 'USAGE')
          AND has_table_privilege(tbl.oid, 'SELECT')
        ORDER BY tbl.relname, idx.relname
    """

    with pool.connection() as conn:
        return conn.execute(
            query,
            (schema, table, table),
        ).fetchall()