from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings


def create_pool(settings: Settings) -> ConnectionPool:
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

    return ConnectionPool(
        conninfo=conninfo,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        timeout=settings.db_connect_timeout,
        kwargs={"row_factory": dict_row},
        open=False,
    )
