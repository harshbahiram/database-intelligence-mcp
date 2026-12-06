import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.data_quality import (
    calculate_percentage,
    detect_duplicates,
    detect_null_values,
)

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

def analyze_nulls(
    pool: ConnectionPool,
    **overrides,
) -> dict:
    arguments = {
        "pool": pool,
        "schema": "quality_test",
        "table": "customers",
        **overrides,
    }

    return detect_null_values(**arguments)


@pytest.mark.parametrize(
    ("count", "total", "expected"),
    [
        (2, 8, 25.0),
        (1, 3, 33.33),
        (0, 8, 0.0),
        (8, 8, 100.0),
        (0, 0, None),
    ],
)
def test_calculate_percentage(
    count: int,
    total: int,
    expected: float | None,
) -> None:
    assert calculate_percentage(
        count,
        total,
    ) == expected


def test_null_analysis_all_columns(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(pool)

    assert result["total_rows"] == 8
    assert result["total_columns"] == 5
    assert result["total_cells"] == 40
    assert result["missing_cells"] == 4
    assert result["overall_completeness"] == 90.0


def test_selected_columns(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(
        pool,
        columns=["email", "city"],
    )

    assert result["total_columns"] == 2
    assert result["total_cells"] == 16
    assert result["missing_cells"] == 4
    assert result["overall_completeness"] == 75.0


def test_email_null_statistics(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(
        pool,
        columns=["email"],
    )

    profile = result["columns"][0]

    assert profile["column"] == "email"
    assert profile["null_count"] == 2
    assert profile["non_null_count"] == 6
    assert profile["null_percentage"] == 25.0
    assert profile["completeness_percentage"] == 75.0


def test_non_nullable_column(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(
        pool,
        columns=["name"],
    )

    profile = result["columns"][0]

    assert profile["is_nullable"] is False
    assert profile["null_count"] == 0
    assert profile["completeness_percentage"] == 100.0


def test_nullable_column(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(
        pool,
        columns=["email"],
    )

    assert result["columns"][0]["is_nullable"] is True


def test_incomplete_rows(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(pool)

    assert result["incomplete_rows"] == 3
    assert result["complete_rows"] == 5


def test_columns_with_nulls(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(pool)

    assert result["columns_with_nulls"] == 2


def test_complete_column(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(
        pool,
        columns=["id"],
    )

    assert result["missing_cells"] == 0
    assert result["complete_rows"] == 8
    assert result["overall_completeness"] == 100.0


def test_empty_table(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(
        pool,
        schema="performance_test",
        table="events",
    )

    assert result["total_rows"] == 0
    assert result["missing_cells"] == 0
    assert result["overall_completeness"] is None

    assert all(
        profile["null_percentage"] is None
        for profile in result["columns"]
    )


@pytest.mark.parametrize(
    "columns",
    [
        [],
        ["email", "email"],
        ["unknown_column"],
        ['email"; DROP TABLE customers; --'],
    ],
)
def test_null_analysis_invalid_columns(
    pool: ConnectionPool,
    columns: list[str],
) -> None:
    with pytest.raises(ValueError):
        analyze_nulls(
            pool,
            columns=columns,
        )


@pytest.mark.parametrize(
    "schema",
    [
        "unknown_schema",
        "pg_catalog",
        "information_schema",
        "public'; DROP SCHEMA public; --",
    ],
)
def test_null_analysis_invalid_schema(
    pool: ConnectionPool,
    schema: str,
) -> None:
    with pytest.raises(ValueError):
        analyze_nulls(
            pool,
            schema=schema,
        )


def test_null_analysis_unknown_table(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        analyze_nulls(
            pool,
            table="unknown_table",
        )


def test_null_analysis_restricted_column(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        analyze_nulls(
            pool,
            schema="security_test",
            table="accounts",
            columns=["password_hash"],
        )


def test_null_analysis_accessible_columns(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(
        pool,
        schema="security_test",
        table="accounts",
    )

    columns = {
        profile["column"]
        for profile in result["columns"]
    }

    assert columns == {"id", "username"}


def test_null_analysis_summary_consistency(
    pool: ConnectionPool,
) -> None:
    result = analyze_nulls(pool)

    assert result["missing_cells"] == sum(
        profile["null_count"]
        for profile in result["columns"]
    )

    assert result["total_rows"] == (
        result["complete_rows"]
        + result["incomplete_rows"]
    )


def test_null_analysis_connection_recovery(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        analyze_nulls(
            pool,
            columns=["invalid_column"],
        )

    result = analyze_nulls(pool)

    assert result["total_rows"] == 8