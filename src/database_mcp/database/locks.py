from psycopg import sql

from database_mcp.analyzers.locks import (
    blocking_finding,
    contention_notice,
    lock_page,
)
from database_mcp.config import Settings
from database_mcp.contracts import DatabasePool, Row, required_row
from database_mcp.database.query import resolve_limit


def get_database_locks(
    pool: DatabasePool,
    settings: Settings,
    waiting_only: bool = False,
    limit: int | None = None,
    long_wait_seconds: int = 30,
) -> Row:
    """Monitor database locks and blocking relationships."""

    limit = resolve_limit(settings, limit)

    if not 1 <= long_wait_seconds <= 86400:
        raise ValueError("long_wait_seconds must be between 1 and 86400.")

    locks_query = """
        SELECT
            l.pid,
            l.locktype AS lock_type,
            l.mode,
            l.granted,
            l.fastpath,

            a.usename AS username,
            a.state,
            a.wait_event_type,
            a.wait_event,

            CASE
                WHEN has_schema_privilege(n.oid, 'USAGE')
                 AND has_table_privilege(c.oid, 'SELECT')
                THEN n.nspname
            END AS schema,

            CASE
                WHEN has_schema_privilege(n.oid, 'USAGE')
                 AND has_table_privilege(c.oid, 'SELECT')
                THEN c.relname
            END AS relation,

            l.waitstart::text AS wait_started_at,

            CASE
                WHEN NOT l.granted
                 AND l.waitstart IS NOT NULL
                THEN GREATEST(
                    0,
                    EXTRACT(
                        EPOCH FROM (
                            statement_timestamp() - l.waitstart
                        )
                    )::bigint
                )
            END AS wait_duration_seconds

        FROM pg_catalog.pg_locks l

        JOIN pg_catalog.pg_stat_activity a
            ON a.pid = l.pid

        LEFT JOIN pg_catalog.pg_class c
            ON c.oid = l.relation
            AND l.database = (
                SELECT oid
                FROM pg_catalog.pg_database
                WHERE datname = current_database()
            )

        LEFT JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace

        WHERE a.datname = current_database()
          AND a.backend_type = 'client backend'
          AND l.pid <> pg_backend_pid()

        ORDER BY
            l.granted ASC,
            l.waitstart ASC NULLS LAST,
            l.pid,
            l.locktype,
            l.mode
    """

    blocking_query = """
        SELECT DISTINCT
            blocked.pid AS blocked_pid,
            blocked.usename AS blocked_username,
            blocker.pid AS blocking_pid,
            blocking.usename AS blocking_username,
            blocking.state AS blocking_state

        FROM pg_catalog.pg_stat_activity blocked

        CROSS JOIN LATERAL unnest(
            pg_blocking_pids(blocked.pid)
        ) AS blocker(pid)

        LEFT JOIN pg_catalog.pg_stat_activity blocking
            ON blocking.pid = blocker.pid

        WHERE blocked.datname = current_database()
          AND blocked.backend_type = 'client backend'
          AND blocked.pid <> pg_backend_pid()
          AND blocked.wait_event_type = 'Lock'

        ORDER BY blocked.pid, blocker.pid
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            database = required_row(conn.execute("SELECT current_database() AS database"))

            with conn.cursor() as cursor:
                page = lock_page(cursor.stream(locks_query), waiting_only, long_wait_seconds, limit)
            # Compute summaries on the complete graph and return bounded detail pages.
            graph = required_row(
                conn.execute(
                    sql.SQL("""
                WITH edges AS MATERIALIZED ({}), groups AS (
                    SELECT blocking_pid, min(blocked_pid) AS first_pid,
                           array_agg(blocked_pid ORDER BY blocked_pid) AS blocked
                    FROM edges GROUP BY blocking_pid HAVING blocking_pid = 0 OR count(*) >= 2
                )
                SELECT count(*) AS blocking_relationships,
                       count(DISTINCT blocked_pid) AS blocked_sessions,
                       count(DISTINCT blocking_pid) FILTER (WHERE blocking_pid <> 0)
                           AS blocking_sessions,
                       coalesce(bool_or(blocking_pid = 0), false) AS prepared_transaction_blockers,
                       (SELECT count(*) FROM groups) AS group_count,
                       (SELECT json_agg(g) FROM (SELECT * FROM groups
                            ORDER BY first_pid, blocking_pid LIMIT %s) g) AS groups,
                       (SELECT json_agg(e) FROM (SELECT * FROM edges
                            ORDER BY blocked_pid, blocking_pid LIMIT %s) e) AS details
                FROM edges
            """).format(sql.SQL(blocking_query)),
                    (limit, limit),
                )
            )
    relationships = graph.pop("details") or []
    groups = graph.pop("groups") or []
    findings = page["findings"]
    for group in groups[: limit - len(findings)]:
        findings.append(blocking_finding(group["blocking_pid"], group["blocked"]))
    group_count = graph.pop("group_count")
    if graph["blocking_relationships"] and len(findings) < limit:
        findings.append(contention_notice())
    finding_count = page["finding_count"] + group_count + bool(graph["blocking_relationships"])

    return {
        "database": database["database"],
        "waiting_only": waiting_only,
        "long_wait_seconds": long_wait_seconds,
        **page,
        "blocking_summary": graph,
        "blocking_relationships": relationships,
        "blocking_relationships_truncated": graph["blocking_relationships"] > limit,
        "finding_count": finding_count,
        "findings_truncated": finding_count > limit,
        "limit": limit,
        "note": (
            "Lock information is a point-in-time observation. "
            "Session visibility depends on database permissions. "
            "Relation names require table access. "
            "A blocking PID of zero represents a prepared "
            "transaction. No sessions have been terminated."
        ),
    }
