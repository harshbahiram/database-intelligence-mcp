from psycopg_pool import ConnectionPool

from database_mcp.analyzers.locks import (
    analyze_lock_contention,
    summarize_blocking,
    summarize_locks,
)
from database_mcp.config import Settings
from database_mcp.database.query import resolve_limit


def get_database_locks(
    pool: ConnectionPool,
    settings: Settings,
    waiting_only: bool = False,
    limit: int | None = None,
    long_wait_seconds: int = 30,
) -> dict:
    """Monitor database locks and blocking relationships."""

    limit = resolve_limit(settings, limit)

    if not 1 <= long_wait_seconds <= 86400:
        raise ValueError(
            "long_wait_seconds must be between 1 and 86400."
        )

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

            database = conn.execute(
                "SELECT current_database() AS database"
            ).fetchone()

            locks = conn.execute(
                locks_query
            ).fetchall()

            relationships = conn.execute(
                blocking_query
            ).fetchall()

    filtered = [
        lock for lock in locks
        if not waiting_only or not lock["granted"]
    ]

    findings = analyze_lock_contention(
        locks=locks,
        relationships=relationships,
        long_wait_seconds=long_wait_seconds,
    )

    return {
        "database": database["database"],
        "waiting_only": waiting_only,
        "long_wait_seconds": long_wait_seconds,
        "summary": summarize_locks(locks),
        "blocking_summary": summarize_blocking(
            relationships
        ),
        "matched_locks": len(filtered),
        "returned_locks": len(filtered[:limit]),
        "locks": filtered[:limit],
        "blocking_relationships": relationships[:limit],
        "blocking_relationships_truncated": (
            len(relationships) > limit
        ),
        "finding_count": len(findings),
        "findings": findings[:limit],
        "findings_truncated": len(findings) > limit,
        "limit": limit,
        "truncated": len(filtered) > limit,
        "note": (
            "Lock information is a point-in-time observation. "
            "Session visibility depends on database permissions. "
            "Relation names require table access. "
            "A blocking PID of zero represents a prepared "
            "transaction. No sessions have been terminated."
        ),
    }