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
