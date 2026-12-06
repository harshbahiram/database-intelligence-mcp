import pytest
from psycopg.errors import InsufficientPrivilege
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.query import (
    execute_query,
    preview_table,
)


def test_preview_authorized_columns(
    pool: ConnectionPool,
) -> None:
    result = preview_table(
        pool,
        Settings(),
        table="accounts",
        schema="security_test",
    )

    assert result["columns"] == ["id", "username"]
    assert result["row_count"] == 1


def test_preview_excludes_sensitive_data(
    pool: ConnectionPool,
) -> None:
    result = preview_table(
        pool,
        Settings(),
        table="accounts",
        schema="security_test",
    )

    row = result["rows"][0]

    assert "email" not in row
    assert "password_hash" not in row
    assert "api_key" not in row


def test_execute_authorized_columns(
    pool: ConnectionPool,
) -> None:
    result = execute_query(
        pool,
        Settings(),
        """
        SELECT id, username
        FROM security_test.accounts
        """,
    )

    assert result["row_count"] == 1
    assert result["rows"][0]["username"] == "demo_user"


@pytest.mark.parametrize(
    "column",
    ["email", "password_hash", "api_key"],
)
def test_execute_restricted_column(
    pool: ConnectionPool,
    column: str,
) -> None:
    with pytest.raises(InsufficientPrivilege):
        execute_query(
            pool,
            Settings(),
            f"SELECT {column} FROM security_test.accounts",
        )


def test_execute_restricted_wildcard(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(InsufficientPrivilege):
        execute_query(
            pool,
            Settings(),
            "SELECT * FROM security_test.accounts",
        )


def test_sensitive_column_alias_bypass(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(InsufficientPrivilege):
        execute_query(
            pool,
            Settings(),
            """
            SELECT password_hash AS username
            FROM security_test.accounts
            """,
        )


def test_sensitive_column_function_bypass(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(InsufficientPrivilege):
        execute_query(
            pool,
            Settings(),
            """
            SELECT LENGTH(api_key)
            FROM security_test.accounts
            """,
        )


def test_sensitive_column_subquery_bypass(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(InsufficientPrivilege):
        execute_query(
            pool,
            Settings(),
            """
            SELECT username
            FROM security_test.accounts
            WHERE id IN (
                SELECT id
                FROM security_test.accounts
                WHERE api_key IS NOT NULL
            )
            """,
        )


def test_connection_recovery_after_denial(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(InsufficientPrivilege):
        execute_query(
            pool,
            Settings(),
            """
            SELECT password_hash
            FROM security_test.accounts
            """,
        )

    result = execute_query(
        pool,
        Settings(),
        "SELECT 1 AS value",
    )

    assert result["rows"][0]["value"] == 1

@pytest.mark.parametrize(
    "schema",
    [
        "pg_catalog",
        "information_schema",
        "pg_toast",
    ],
)
def test_preview_system_schema(
    pool: ConnectionPool,
    schema: str,
) -> None:
    with pytest.raises(
        ValueError,
        match="System schema previews are not allowed",
    ):
        preview_table(
            pool,
            Settings(),
            table="example",
            schema=schema,
        )

def test_explicit_read_only_transaction(
    pool: ConnectionPool,
) -> None:
    with pool.connection() as conn:
        conn.execute("SET default_transaction_read_only = off")
        conn.commit()

        try:
            with conn.transaction():
                conn.execute("SET TRANSACTION READ ONLY")

                result = conn.execute(
                    "SHOW transaction_read_only"
                ).fetchone()

                assert result["transaction_read_only"] == "on"
        finally:
            conn.execute(
                "SET default_transaction_read_only = on"
            )
            conn.commit()