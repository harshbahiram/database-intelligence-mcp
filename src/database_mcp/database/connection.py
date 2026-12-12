from psycopg import Connection, Cursor, sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.contracts import DatabasePool, Row
from database_mcp.security.runtime import remaining_ms


class RequestCursor(Cursor):
    def apply_deadline(self):
        ms = remaining_ms(statement=True)
        if ms is not None:
            super().execute(sql.SQL("SET LOCAL statement_timeout = {}").format(sql.Literal(ms)))

    def execute(self, query, params=None, **kwargs):
        self.apply_deadline()
        return super().execute(query, params, **kwargs)

    def stream(self, query, params=None, **kwargs):
        self.apply_deadline()
        yield from super().stream(query, params, **kwargs)


class RequestPool(ConnectionPool[Connection[Row]]):
    def getconn(self, timeout: float | None = None) -> Connection[Row]:
        remaining = remaining_ms()
        if remaining is not None:
            timeout = min(self.timeout if timeout is None else timeout, remaining / 1000)
        return super().getconn(timeout)


def verify_reader(conn: Connection[Row]) -> None:
    """Accept a dedicated login with direct grants and no grantable parent roles."""
    with conn.transaction():
        row = conn.execute("""
            SELECT current_user = session_user
              AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
                       OR r.rolreplication OR r.rolbypassrls)
              AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid)
              AND NOT has_database_privilege(current_database(), 'CREATE,TEMPORARY')
              AND NOT EXISTS (SELECT FROM pg_database WHERE datname=current_database()
                              AND datdba=r.oid)
              AND NOT EXISTS (
                SELECT FROM pg_namespace n
                WHERE n.nspowner = r.oid OR has_schema_privilege(n.oid, 'CREATE'))
              AND NOT EXISTS (
                SELECT FROM pg_class c
                WHERE c.relowner = r.oid OR
                    (c.relkind IN ('r','p','v','m','f') AND (
                        has_table_privilege(c.oid, 'INSERT,DELETE,TRUNCATE,TRIGGER,REFERENCES')
                        OR has_any_column_privilege(c.oid, 'INSERT,REFERENCES')
                        -- PostgreSQL grants PUBLIC UPDATE on pg_settings for session SET.
                        OR (c.oid <> 'pg_catalog.pg_settings'::regclass
                            AND has_any_column_privilege(c.oid, 'UPDATE'))))
                    OR (c.relkind = 'S' AND has_sequence_privilege(c.oid, 'UPDATE,USAGE')))
              AS safe
            FROM pg_roles r WHERE r.rolname = current_user
        """).fetchone()
        if not row or not row["safe"]:
            raise RuntimeError("Production requires an unprivileged dedicated reader.")


def create_pool(settings: Settings) -> DatabasePool:
    options = " ".join(
        [
            "-c default_transaction_read_only=on",
            f"-c statement_timeout={settings.db_statement_timeout}",
            f"-c lock_timeout={settings.db_lock_timeout}",
            (f"-c idle_in_transaction_session_timeout={settings.db_idle_transaction_timeout}"),
            "-c search_path=pg_catalog,public",
        ]
    )

    ssl_options = {}

    if settings.db_sslrootcert:
        ssl_options["sslrootcert"] = settings.db_sslrootcert

    conninfo = make_conninfo(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password.get_secret_value(),
        connect_timeout=settings.db_connect_timeout,
        sslmode=settings.db_sslmode,
        application_name="database-intelligence-mcp",
        options=options,
        **ssl_options,
    )

    return RequestPool(
        conninfo=conninfo,
        configure=verify_reader if settings.app_env == "production" else None,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        timeout=settings.db_connect_timeout,
        kwargs={"row_factory": dict_row, "cursor_factory": RequestCursor},
        open=False,
    )
