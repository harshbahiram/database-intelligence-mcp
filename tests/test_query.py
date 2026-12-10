import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.query import (
    execute_query,
    preview_table,
    validate_query,
)
from database_mcp.security.sql_validator import (
    QueryValidationError,
)


def test_preview_table(pool: ConnectionPool) -> None:
    result = preview_table(
        pool,
        Settings(),
        table="customers",
    )

    assert result["schema"] == "public"
    assert result["table"] == "customers"
    assert result["row_count"] == 5
    assert "id" in result["columns"]
    assert "name" in result["columns"]


def test_preview_custom_limit(pool: ConnectionPool) -> None:
    result = preview_table(
        pool,
        Settings(),
        table="customers",
        limit=2,
    )

    assert result["row_count"] == 2
    assert result["limit"] == 2


def test_preview_default_limit(pool: ConnectionPool) -> None:
    settings = Settings()

    result = preview_table(
        pool,
        settings,
        table="customers",
    )

    assert result["limit"] == settings.query_default_limit


@pytest.mark.parametrize("limit", [0, -1, 1001])
def test_preview_invalid_limit(
    pool: ConnectionPool,
    limit: int,
) -> None:
    settings = Settings(
        query_default_limit=100,
        query_max_rows=1000,
    )

    with pytest.raises(ValueError, match="Limit must be"):
        preview_table(
            pool,
            settings,
            table="customers",
            limit=limit,
        )


def test_preview_unknown_table(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError, match="not found or inaccessible"):
        preview_table(
            pool,
            Settings(),
            table="unknown_table",
        )


def test_preview_unknown_schema(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError, match="not found or inaccessible"):
        preview_table(
            pool,
            Settings(),
            table="customers",
            schema="unknown_schema",
        )


def test_preview_table_sql_injection(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError, match="not found or inaccessible"):
        preview_table(
            pool,
            Settings(),
            table="customers; DROP TABLE customers; --",
        )


def test_preview_schema_sql_injection(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError, match="not found or inaccessible"):
        preview_table(
            pool,
            Settings(),
            table="customers",
            schema="public; DROP SCHEMA public; --",
        )


def test_validate_valid_query() -> None:
    result = validate_query(
        Settings(),
        "SELECT * FROM customers",
    )

    assert result["valid"] is True
    assert result["query_type"] == "Select"
    assert result["error"] is None


def test_validate_invalid_query() -> None:
    result = validate_query(
        Settings(),
        "DELETE FROM customers",
    )

    assert result["valid"] is False
    assert result["error"] is not None


def test_validate_prohibited_function() -> None:
    result = validate_query(
        Settings(),
        "SELECT pg_sleep(10)",
    )

    assert result["valid"] is False


def test_validate_empty_query() -> None:
    result = validate_query(Settings(), "")

    assert result["valid"] is False


def test_execute_query(pool: ConnectionPool) -> None:
    result = execute_query(
        pool,
        Settings(),
        "SELECT id, name FROM customers ORDER BY id",
    )

    assert result["row_count"] == 5
    assert result["columns"] == ["id", "name"]
    assert result["truncated"] is False


def test_execute_aggregate_query(pool: ConnectionPool) -> None:
    result = execute_query(
        pool,
        Settings(),
        "SELECT COUNT(*) AS total FROM customers",
    )

    assert result["row_count"] == 1
    assert result["rows"][0]["total"] == 5


def test_execute_query_limit(pool: ConnectionPool) -> None:
    result = execute_query(
        pool,
        Settings(),
        "SELECT * FROM customers ORDER BY id",
        limit=2,
    )

    assert result["row_count"] == 2
    assert result["limit"] == 2
    assert result["truncated"] is True


def test_execute_exact_limit(pool: ConnectionPool) -> None:
    result = execute_query(
        pool,
        Settings(),
        "SELECT * FROM customers",
        limit=5,
    )

    assert result["row_count"] == 5
    assert result["truncated"] is False


def test_execute_empty_result(pool: ConnectionPool) -> None:
    result = execute_query(
        pool,
        Settings(),
        "SELECT id FROM customers WHERE id = -1",
    )

    assert result["row_count"] == 0
    assert result["rows"] == []
    assert result["columns"] == ["id"]
    assert result["truncated"] is False


def test_execute_join_query(pool: ConnectionPool) -> None:
    result = execute_query(
        pool,
        Settings(),
        """
        SELECT o.id, c.name
        FROM orders o
        JOIN customers c ON c.id = o.customer_id
        """,
    )

    assert result["row_count"] == 5
    assert result["columns"] == ["id", "name"]


@pytest.mark.parametrize(
    "query",
    [
        "SELECT 1 AS duplicated, 2 AS duplicated",
        "SELECT o.id, c.id FROM orders o JOIN customers c ON c.id = o.customer_id",
        "SELECT * FROM orders o JOIN customers c ON c.id = o.customer_id",
        "SELECT 1 AS duplicated, 2 AS duplicated WHERE FALSE",
    ],
)
def test_duplicate_result_labels_rejected(pool, query):
    with pytest.raises(ValueError, match="unique aliases"):
        execute_query(pool, Settings(), query)


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM customers",
        "DROP TABLE customers",
        "SELECT pg_sleep(10)",
        "SELECT 1; SELECT 2",
        "SELECT * FROM customers FOR UPDATE",
    ],
)
def test_execute_prohibited_query(
    pool: ConnectionPool,
    query: str,
) -> None:
    with pytest.raises(QueryValidationError):
        execute_query(pool, Settings(), query)


@pytest.mark.parametrize("limit", [0, -1, 1001])
def test_execute_invalid_limit(
    pool: ConnectionPool,
    limit: int,
) -> None:
    settings = Settings(
        query_default_limit=100,
        query_max_rows=1000,
    )

    with pytest.raises(ValueError, match="Limit must be"):
        execute_query(
            pool,
            settings,
            "SELECT * FROM customers",
            limit=limit,
        )


def test_execute_read_only_transaction(
    pool: ConnectionPool,
) -> None:
    result = execute_query(
        pool,
        Settings(),
        "SELECT 1 AS value",
    )

    assert result["rows"][0]["value"] == 1

    with pool.connection() as conn:
        setting = conn.execute("SHOW transaction_read_only").fetchone()

    assert setting["transaction_read_only"] == "on"
