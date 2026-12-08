from psycopg_pool import ConnectionPool
from database_mcp.analyzers.health import analyze_database_health

def check_connection(pool: ConnectionPool) -> dict:
    with pool.connection() as conn:
        result = conn.execute("""
            SELECT
                current_database() AS database,
                current_user AS username,
                current_setting('transaction_read_only') AS read_only,
                current_setting('server_version') AS version
        """).fetchone()

    return {"status": "connected", "message": "Database connection is healthy.", **result}

def get_database_health(pool: ConnectionPool) -> dict:
    """Retrieve PostgreSQL operational health metrics."""

    query = """
        SELECT
            current_database() AS database,
            current_user AS username,
            current_setting('server_version') AS version,
            current_setting('transaction_read_only') AS read_only,

            pg_postmaster_start_time()::text AS server_started_at,

            EXTRACT(
                EPOCH FROM (
                    clock_timestamp() - pg_postmaster_start_time()
                )
            )::bigint AS uptime_seconds,

            current_setting('max_connections')::integer
                AS max_connections,

            (
                SELECT COUNT(*)
                FROM pg_catalog.pg_stat_activity
                WHERE backend_type = 'client backend'
            ) AS server_connections,

            d.numbackends AS database_connections,
            d.xact_commit AS transactions_committed,
            d.xact_rollback AS transactions_rolled_back,
            d.blks_read AS blocks_read,
            d.blks_hit AS blocks_hit,
            d.tup_returned AS tuples_returned,
            d.tup_fetched AS tuples_fetched,
            d.tup_inserted AS tuples_inserted,
            d.tup_updated AS tuples_updated,
            d.tup_deleted AS tuples_deleted,
            d.temp_files AS temporary_files,
            d.temp_bytes AS temporary_bytes,
            d.deadlocks AS deadlocks,
            d.stats_reset::text AS statistics_reset_at

        FROM pg_catalog.pg_stat_database d
        WHERE d.datname = current_database()
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")
            metrics = conn.execute(query).fetchone()

    if metrics is None:
        raise RuntimeError(
            "Database health statistics are unavailable."
        )

    return {
        "database": metrics["database"],
        "username": metrics["username"],
        "version": metrics["version"],
        "read_only": metrics["read_only"],
        "server_started_at": metrics["server_started_at"],
        "uptime_seconds": metrics["uptime_seconds"],
        "statistics_reset_at": metrics["statistics_reset_at"],
        "connections": {
            "server_connections": metrics["server_connections"],
            "database_connections": metrics["database_connections"],
            "max_connections": metrics["max_connections"],
        },
        "transactions": {
            "committed": metrics["transactions_committed"],
            "rolled_back": metrics["transactions_rolled_back"],
        },
        "cache": {
            "blocks_read": metrics["blocks_read"],
            "blocks_hit": metrics["blocks_hit"],
        },
        "activity": {
            "tuples_returned": metrics["tuples_returned"],
            "tuples_fetched": metrics["tuples_fetched"],
            "tuples_inserted": metrics["tuples_inserted"],
            "tuples_updated": metrics["tuples_updated"],
            "tuples_deleted": metrics["tuples_deleted"],
        },
        "temporary_storage": {
            "files": metrics["temporary_files"],
            "bytes": metrics["temporary_bytes"],
        },
        "reliability": {
            "deadlocks": metrics["deadlocks"],
        },
        "health": analyze_database_health(metrics),
        "note": (
            "Database statistics are cumulative since their last "
            "reset. Health findings are heuristic indicators, "
            "not guarantees of database availability."
        ),
    }