import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.query import preview_table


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
