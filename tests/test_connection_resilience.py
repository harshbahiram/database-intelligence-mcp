import pytest
from psycopg import errors
from psycopg_pool import PoolTimeout

from database_mcp.config import Settings
from database_mcp.database.connection import create_pool
from database_mcp.database.health import check_connection


@pytest.fixture
def single_connection_pool():
    settings = Settings(
        db_pool_min_size=1,
        db_pool_max_size=1,
    )

    with create_pool(settings) as pool:
        pool.wait(timeout=5)
        yield pool


def test_connection_pool_initialization(single_connection_pool):
    assert not single_connection_pool.closed

    result = check_connection(single_connection_pool)

    assert result["status"] == "connected"


def test_pool_exhaustion(single_connection_pool):
    with single_connection_pool.connection():
        with pytest.raises(PoolTimeout):
            with single_connection_pool.connection(timeout=0.2):
                pytest.fail("Unexpected connection acquisition")


def test_pool_recovers_after_exhaustion(single_connection_pool):
    with single_connection_pool.connection():
        with pytest.raises(PoolTimeout):
            with single_connection_pool.connection(timeout=0.2):
                pytest.fail("Unexpected connection acquisition")

    result = check_connection(single_connection_pool)

    assert result["status"] == "connected"


def test_statement_timeout(single_connection_pool):
    with single_connection_pool.connection() as conn:
        with pytest.raises(errors.QueryCanceled):
            with conn.transaction():
                conn.execute(
                    "SET LOCAL statement_timeout = '100ms'"
                )

                conn.execute("SELECT pg_sleep(1)")


def test_connection_recovers_after_statement_timeout(
    single_connection_pool,
):
    with single_connection_pool.connection() as conn:
        with pytest.raises(errors.QueryCanceled):
            with conn.transaction():
                conn.execute(
                    "SET LOCAL statement_timeout = '100ms'"
                )

                conn.execute("SELECT pg_sleep(1)")

        result = conn.execute(
            "SELECT 1 AS value"
        ).fetchone()

    assert result["value"] == 1


def test_timeout_setting_is_restored(single_connection_pool):
    with single_connection_pool.connection() as conn:
        original = conn.execute(
            "SHOW statement_timeout"
        ).fetchone()

    with single_connection_pool.connection() as conn:
        with pytest.raises(errors.QueryCanceled):
            with conn.transaction():
                conn.execute(
                    "SET LOCAL statement_timeout = '100ms'"
                )

                conn.execute("SELECT pg_sleep(1)")

    with single_connection_pool.connection() as conn:
        restored = conn.execute(
            "SHOW statement_timeout"
        ).fetchone()

    assert restored == original


@pytest.mark.parametrize(
    ("statement", "expected_error"),
    [
        (
            "SELECT 1 / 0",
            errors.DivisionByZero,
        ),
        (
            "SELECT * FROM public.mcp_nonexistent_table",
            errors.UndefinedTable,
        ),
        (
            "SELECT mcp_nonexistent_column FROM public.customers",
            errors.UndefinedColumn,
        ),
        (
            "SELECT password_hash FROM security_test.accounts",
            errors.InsufficientPrivilege,
        ),
        (
            "DELETE FROM public.customers WHERE FALSE",
            errors.ReadOnlySqlTransaction,
        ),
    ],
)
def test_transaction_recovery(
    single_connection_pool,
    statement,
    expected_error,
):
    with single_connection_pool.connection() as conn:
        with pytest.raises(expected_error):
            with conn.transaction():
                conn.execute(statement)

        result = conn.execute(
            "SELECT 42 AS value"
        ).fetchone()

    assert result["value"] == 42


def test_application_exception_recovery(single_connection_pool):
    with pytest.raises(RuntimeError, match="Application failure"):
        with single_connection_pool.connection() as conn:
            conn.execute("SELECT 1")

            raise RuntimeError("Application failure")

    result = check_connection(single_connection_pool)

    assert result["status"] == "connected"


def test_closed_connection_is_replaced(single_connection_pool):
    with single_connection_pool.connection() as conn:
        conn.close()

    with single_connection_pool.connection(timeout=5) as conn:
        result = conn.execute(
            "SELECT 1 AS value"
        ).fetchone()

    assert result["value"] == 1


def test_read_only_mode_preserved_after_failure(
    single_connection_pool,
):
    with single_connection_pool.connection() as conn:
        with pytest.raises(errors.DivisionByZero):
            with conn.transaction():
                conn.execute("SELECT 1 / 0")

    with single_connection_pool.connection() as conn:
        result = conn.execute("""
            SELECT current_setting(
                'transaction_read_only'
            ) AS read_only
        """).fetchone()

    assert result["read_only"] == "on"


def test_replacement_connection_is_read_only(
    single_connection_pool,
):
    with single_connection_pool.connection() as conn:
        conn.close()

    with single_connection_pool.connection(timeout=5) as conn:
        result = conn.execute("""
            SELECT current_setting(
                'transaction_read_only'
            ) AS read_only
        """).fetchone()

    assert result["read_only"] == "on"


def test_repeated_connection_acquisition(single_connection_pool):
    for expected in range(10):
        with single_connection_pool.connection() as conn:
            result = conn.execute(
                "SELECT %s AS value",
                (expected,),
            ).fetchone()

        assert result["value"] == expected


def test_pool_closes_after_context_exit():
    settings = Settings(
        db_pool_min_size=1,
        db_pool_max_size=1,
    )

    pool = create_pool(settings)

    with pool:
        pool.wait(timeout=5)

        assert not pool.closed

    assert pool.closed