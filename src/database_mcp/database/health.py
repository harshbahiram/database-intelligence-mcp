from psycopg_pool import ConnectionPool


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
