from unittest.mock import MagicMock

import pytest
from psycopg import connect
from psycopg.rows import dict_row

from tests.db_target import FixtureTarget

RUN = "a" * 32
MARKER = "b" * 32


def settings(**overrides):
    return {
        "MCP_TEST_RUN": RUN,
        "MCP_TEST_MARKER": MARKER,
        "MCP_TEST_PORT": "51987",
        "MCP_TEST_PASSWORD": "synthetic-test-value",
        **overrides,
    }


@pytest.mark.parametrize("missing", list(settings()))
def test_incomplete_configuration_rejected(missing):
    env = settings(DB_NAME="ordinary", DB_PASSWORD="ordinary")
    del env[missing]
    with pytest.raises(ValueError, match="disposable"):
        FixtureTarget.from_env(env)


@pytest.mark.parametrize("port", ["", "abc", "5432", "5433", "0", "65536"])
def test_ambiguous_port_rejected(port):
    with pytest.raises(ValueError, match="disposable"):
        FixtureTarget.from_env(settings(MCP_TEST_PORT=port))


def test_production_rejected():
    with pytest.raises(ValueError, match="production"):
        FixtureTarget.from_env(settings(APP_ENV="production"))


@pytest.mark.parametrize(
    ("database", "role", "marker"),
    [
        ("ordinary", "mcp_reader", MARKER),
        (f"mcp_test_{RUN}", "postgres", MARKER),
        (f"mcp_test_{RUN}", "mcp_reader", None),
        (f"mcp_test_{RUN}", "mcp_reader", "stale"),
    ],
)
def test_wrong_identity_refused_before_any_mutation(database, role, marker):
    target = FixtureTarget.from_env(settings())
    conn = MagicMock()
    conn.execute.return_value.fetchone.return_value = {
        "database": database,
        "role": role,
        "marker": marker,
    }
    with pytest.raises(ValueError, match="identity"):
        target.verify(conn)
    (statement,), _ = conn.execute.call_args
    assert statement.strip().startswith("SELECT")
    assert ";" not in statement
    conn.execute.assert_called_once()


def test_disposable_target_verified(pool, fixture_target):
    with pool.connection() as conn:
        fixture_target.verify(conn)
        assert conn.info.dbname == fixture_target.name


def test_unmarked_sibling_database_stays_untouched(fixture_target):
    # The sibling belongs to this run's container. No application DSN is used.
    with connect(
        host="127.0.0.1",
        port=fixture_target.port,
        dbname="postgres",
        user="mcp_reader",
        password=fixture_target.password,
        row_factory=dict_row,
        options="-c default_transaction_read_only=on",
    ) as conn:
        snapshot = "SELECT oid, relname FROM pg_catalog.pg_class ORDER BY oid"
        before = conn.execute(snapshot).fetchall()
        with pytest.raises(ValueError, match="identity"):
            fixture_target.verify(conn)
        assert conn.execute(snapshot).fetchall() == before
