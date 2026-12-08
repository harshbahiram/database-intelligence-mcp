from psycopg_pool import ConnectionPool

from database_mcp.analyzers.connections import (
    analyze_connections,
    summarize_connections,
)
from database_mcp.config import Settings
from database_mcp.database.query import resolve_limit


def get_active_connections(
    pool: ConnectionPool,
    settings: Settings,
    state: str | None = None,
    limit: int | None = None,
    long_query_seconds: int = 60,
    long_transaction_seconds: int = 300,
    idle_transaction_seconds: int = 60,
) -> dict:
    """Monitor client sessions connected to the current database."""

    limit = resolve_limit(settings, limit)

    allowed_states = {
        "active",
        "idle",
        "idle in transaction",
        "idle in transaction (aborted)",
        "fastpath function call",
        "disabled",
        "unknown",
    }

    if state is not None and state not in allowed_states:
        raise ValueError("Invalid connection state.")

    thresholds = {
        "long_query_seconds": long_query_seconds,
        "long_transaction_seconds": long_transaction_seconds,
        "idle_transaction_seconds": idle_transaction_seconds,
    }

    for name, value in thresholds.items():
        if not 1 <= value <= 86400:
            raise ValueError(
                f"{name} must be between 1 and 86400."
            )

    query = """
        SELECT
            pid,
            usename AS username,
            application_name,
            state,
            wait_event_type,
            wait_event,

            backend_start::text AS connected_at,
            xact_start::text AS transaction_started_at,

            CASE
                WHEN backend_start IS NOT NULL THEN
                    GREATEST(
                        0,
                        EXTRACT(
                            EPOCH FROM (
                                statement_timestamp() - backend_start
                            )
                        )::bigint
                    )
            END AS connection_duration_seconds,

            CASE
                WHEN state = 'active'
                     AND query_start IS NOT NULL THEN
                    GREATEST(
                        0,
                        EXTRACT(
                            EPOCH FROM (
                                statement_timestamp() - query_start
                            )
                        )::bigint
                    )
            END AS query_duration_seconds,

            CASE
                WHEN xact_start IS NOT NULL THEN
                    GREATEST(
                        0,
                        EXTRACT(
                            EPOCH FROM (
                                statement_timestamp() - xact_start
                            )
                        )::bigint
                    )
            END AS transaction_duration_seconds,

            CASE
                WHEN state_change IS NOT NULL THEN
                    GREATEST(
                        0,
                        EXTRACT(
                            EPOCH FROM (
                                statement_timestamp() - state_change
                            )
                        )::bigint
                    )
            END AS state_duration_seconds

        FROM pg_catalog.pg_stat_activity

        WHERE datname = current_database()
          AND backend_type = 'client backend'
          AND pid <> pg_backend_pid()

        ORDER BY
            CASE WHEN state = 'active' THEN 0 ELSE 1 END,
            xact_start ASC NULLS LAST,
            backend_start ASC NULLS LAST,
            pid
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")

            database = conn.execute(
                "SELECT current_database() AS database"
            ).fetchone()

            sessions = conn.execute(query).fetchall()

    summary = summarize_connections(sessions)

    filtered = [
        session
        for session in sessions
        if state is None
        or (session["state"] or "unknown") == state
    ]

    findings = analyze_connections(
        sessions=filtered,
        **thresholds,
    )

    return {
        "database": database["database"],
        "state_filter": state,
        "summary": summary,
        "matched_connections": len(filtered),
        "returned_connections": len(filtered[:limit]),
        "connections": filtered[:limit],
        "thresholds": thresholds,
        "limit": limit,
        "truncated": len(filtered) > limit,
        "finding_count": len(findings),
        "findings": findings[:limit],
        "findings_truncated": len(findings) > limit,
        "note": (
            "The monitoring session itself is excluded. "
            "Session details depend on PostgreSQL permissions. "
            "Unknown values may indicate restricted visibility. "
            "Wait events do not necessarily indicate problems. "
            "No SQL text or client IP addresses are returned."
        ),
    }