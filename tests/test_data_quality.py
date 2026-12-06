import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.data_quality import detect_duplicates


def detect(
    pool: ConnectionPool,
    columns: list[str],
    **overrides,
) -> dict:
    arguments = {
        "pool": pool,
        "settings": Settings(),
        "schema": "quality_test",
        "table": "customers",
        "columns": columns,
        **overrides,
    }

    return detect_duplicates(**arguments)


def test_single_column_duplicates(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, ["name"])

    assert result["duplicate_groups"] == 2
    assert result["affected_rows"] == 5
    assert result["excess_duplicate_rows"] == 3


def test_composite_duplicates(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, ["name", "email"])

    assert result["duplicate_groups"] == 2
    assert result["affected_rows"] == 5
    assert result["excess_duplicate_rows"] == 3


def test_unique_column(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, ["id"])

    assert result["duplicate_groups"] == 0
    assert result["affected_rows"] == 0
    assert result["excess_duplicate_rows"] == 0
    assert result["groups"] == []


def test_duplicate_group_values(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, ["name"])

    group = result["groups"][0]

    assert group["values"]["name"] == "Amit"
    assert group["occurrences"] == 3


def test_null_duplicate_group(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, ["email"])

    assert any(
        group["values"]["email"] is None
        and group["occurrences"] == 2
        for group in result["groups"]
    )


def test_duplicate_group_limit(
    pool: ConnectionPool,
) -> None:
    result = detect(
        pool,
        ["name"],
        limit=1,
    )

    assert result["duplicate_groups"] == 2
    assert result["returned_groups"] == 1
    assert result["truncated"] is True


def test_exact_duplicate_group_limit(
    pool: ConnectionPool,
) -> None:
    result = detect(
        pool,
        ["name"],
        limit=2,
    )

    assert result["returned_groups"] == 2
    assert result["truncated"] is False


def test_alias_collision(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, ["_mcp_occurrences"])

    assert result["duplicate_groups"] == 4
    assert result["affected_rows"] == 8
    assert result["excess_duplicate_rows"] == 4


@pytest.mark.parametrize(
    "columns",
    [
        [],
        ["name", "name"],
        ["unknown_column"],
        ["name", "unknown_column"],
        ['name"; DROP TABLE customers; --'],
    ],
)
def test_invalid_columns(
    pool: ConnectionPool,
    columns: list[str],
) -> None:
    with pytest.raises(ValueError):
        detect(pool, columns)


@pytest.mark.parametrize(
    "table",
    [
        "unknown_table",
        "customers; DROP TABLE customers;",
    ],
)
def test_invalid_table(
    pool: ConnectionPool,
    table: str,
) -> None:
    with pytest.raises(ValueError):
        detect(pool, ["name"], table=table)


@pytest.mark.parametrize(
    "schema",
    [
        "unknown_schema",
        "pg_catalog",
        "information_schema",
        "public'; DROP SCHEMA public; --",
    ],
)
def test_invalid_schema(
    pool: ConnectionPool,
    schema: str,
) -> None:
    with pytest.raises(ValueError):
        detect(pool, ["name"], schema=schema)


@pytest.mark.parametrize(
    "limit",
    [0, -1, 1001],
)
def test_invalid_duplicate_limit(
    pool: ConnectionPool,
    limit: int,
) -> None:
    with pytest.raises(ValueError):
        detect(pool, ["name"], limit=limit)


def test_restricted_column(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(
            pool,
            ["password_hash"],
            schema="security_test",
            table="accounts",
        )


def test_accessible_restricted_table_column(
    pool: ConnectionPool,
) -> None:
    result = detect(
        pool,
        ["username"],
        schema="security_test",
        table="accounts",
    )

    assert result["duplicate_groups"] == 0


def test_summary_consistency(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, ["name"])

    assert result["excess_duplicate_rows"] == (
        result["affected_rows"]
        - result["duplicate_groups"]
    )


def test_connection_recovery(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(pool, ["invalid_column"])

    result = detect(pool, ["name"])

    assert result["duplicate_groups"] == 2