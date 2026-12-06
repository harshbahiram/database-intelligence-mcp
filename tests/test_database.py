import psycopg
import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.health import check_connection


def test_database_connection(pool: ConnectionPool) -> None:
    result = check_connection(pool)

    assert result["status"] == "connected"
    assert result["database"] == Settings().db_name
    assert result["username"] == Settings().db_user
    assert result["read_only"] == "on"


def test_read_access(pool: ConnectionPool) -> None:
    with pool.connection() as conn:
        result = conn.execute("SELECT COUNT(*) AS total FROM public.customers").fetchone()

    assert result["total"] == 5


def test_write_protection(pool: ConnectionPool) -> None:
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        with pool.connection() as conn:
            conn.execute("DELETE FROM public.customers WHERE FALSE")


def test_write_permission_denied(pool: ConnectionPool) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with pool.connection() as conn:
            conn.execute("SET TRANSACTION READ WRITE")
            conn.execute("DELETE FROM public.customers WHERE FALSE")


def test_connection_reuse_after_error(pool: ConnectionPool) -> None:
    with pytest.raises(psycopg.errors.DivisionByZero):
        with pool.connection() as conn:
            conn.execute("SELECT 1 / 0")

    with pool.connection() as conn:
        result = conn.execute("SELECT 1 AS value").fetchone()

    assert result["value"] == 1


def test_secure_search_path(pool: ConnectionPool) -> None:
    with pool.connection() as conn:
        result = conn.execute("SHOW search_path").fetchone()

    schemas = [schema.strip() for schema in result["search_path"].split(",")]

    assert schemas == ["pg_catalog", "public"]
