import os
from collections.abc import Iterator

import pytest
from psycopg import connect
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.connection import RequestPool, create_pool
from tests.db_target import FixtureTarget


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    for item in items:
        if "fixture_target" in item.fixturenames:
            item.add_marker(pytest.mark.integration)


def guarded_pool(guard):
    def factory(*args, configure=None, **kwargs):
        def configure_connection(conn):
            guard(conn)
            if configure:
                configure(conn)

        return RequestPool(*args, configure=configure_connection, **kwargs)

    return factory


def refuse_connection(conn):
    raise RuntimeError("Database connections require the disposable fixture.")


@pytest.fixture(scope="session", autouse=True)
def isolated_settings():
    with pytest.MonkeyPatch.context() as patch:
        production = os.environ.get("APP_ENV", "").strip().lower() == "production"
        setting_keys = {name.upper() for name in Settings.model_fields}
        for key in list(os.environ):
            if key.upper() in setting_keys or key.upper().startswith("PG"):
                patch.delenv(key)
        patch.setitem(Settings.model_config, "env_file", None)
        # Unit tests may instantiate Settings but cannot acquire a database connection.
        for key, value in {
            "APP_ENV": "testing",
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "1",
            "DB_NAME": "unit",
            "DB_USER": "unit",
            "DB_PASSWORD": "unit",
        }.items():
            patch.setenv(key, value)
        patch.setattr(
            "database_mcp.database.connection.RequestPool",
            guarded_pool(refuse_connection),
        )
        yield production


@pytest.fixture(scope="session")
def fixture_target(isolated_settings):
    if isolated_settings:
        pytest.fail("Refusing production configuration.")
    target = FixtureTarget.from_env(os.environ)
    with connect(
        host="127.0.0.1",
        port=target.port,
        dbname=target.name,
        user="mcp_reader",
        password=target.password,
        connect_timeout=3,
        sslmode="disable",
        options="-c default_transaction_read_only=on",
        row_factory=dict_row,
    ) as conn:
        target.verify(conn)
    with pytest.MonkeyPatch.context() as patch:
        for key, value in {
            "DB_PORT": str(target.port),
            "DB_NAME": target.name,
            "DB_USER": "mcp_reader",
            "DB_PASSWORD": target.password,
            "DB_SSLMODE": "disable",
        }.items():
            patch.setenv(key, value)
        patch.setattr(
            "database_mcp.database.connection.RequestPool",
            guarded_pool(target.verify),
        )
        yield target


@pytest.fixture(scope="session")
def pool(fixture_target) -> Iterator[ConnectionPool]:
    with create_pool(Settings()) as connection_pool:
        connection_pool.wait(timeout=5)
        yield connection_pool
