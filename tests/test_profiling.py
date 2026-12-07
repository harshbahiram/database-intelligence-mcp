from datetime import date

import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.profiling import (
    classify_column_type,
    profile_column,
)


def profile(
    pool: ConnectionPool,
    column: str,
    **overrides,
) -> dict:
    arguments = {
        "pool": pool,
        "settings": Settings(),
        "schema": "profiling_test",
        "table": "records",
        "column": column,
        **overrides,
    }

    return profile_column(**arguments)


@pytest.mark.parametrize(
    ("type_name", "expected"),
    [
        ("int4", "numeric"),
        ("numeric", "numeric"),
        ("float8", "numeric"),
        ("text", "text"),
        ("varchar", "text"),
        ("date", "temporal"),
        ("timestamp", "temporal"),
        ("bool", "boolean"),
        ("json", "other"),
        ("uuid", "other"),
    ],
)
def test_type_classification(
    type_name: str,
    expected: str,
) -> None:
    assert classify_column_type(type_name) == expected


def test_numeric_profile(pool: ConnectionPool) -> None:
    result = profile(pool, "amount")

    assert result["category"] == "numeric"
    assert result["total_rows"] == 6
    assert result["non_null_count"] == 5
    assert result["null_count"] == 1


def test_numeric_statistics(pool: ConnectionPool) -> None:
    statistics = profile(pool, "amount")["statistics"]

    assert statistics["minimum"] == 100
    assert statistics["maximum"] == 500
    assert statistics["mean"] == 300


def test_standard_deviation(pool: ConnectionPool) -> None:
    statistics = profile(pool, "amount")["statistics"]

    assert float(
        statistics["standard_deviation"]
    ) == pytest.approx(141.421356, rel=1e-6)


def test_numeric_completeness(pool: ConnectionPool) -> None:
    result = profile(pool, "amount")

    assert result["completeness_percentage"] == 83.33


def test_numeric_uniqueness(pool: ConnectionPool) -> None:
    result = profile(pool, "amount")

    assert result["distinct_count"] == 5
    assert result["uniqueness_percentage"] == 100.0


def test_text_profile(pool: ConnectionPool) -> None:
    result = profile(pool, "description")

    assert result["category"] == "text"
    assert result["non_null_count"] == 5


def test_text_lengths(pool: ConnectionPool) -> None:
    statistics = profile(
        pool,
        "description",
    )["statistics"]

    assert statistics["min_length"] == 0
    assert statistics["max_length"] == 8
    assert float(statistics["avg_length"]) == pytest.approx(4.2)


def test_empty_text_values(pool: ConnectionPool) -> None:
    statistics = profile(
        pool,
        "description",
    )["statistics"]

    assert statistics["empty_count"] == 1


def test_whitespace_values(pool: ConnectionPool) -> None:
    statistics = profile(
        pool,
        "description",
    )["statistics"]

    assert statistics["whitespace_count"] == 1


def test_categorical_cardinality(
    pool: ConnectionPool,
) -> None:
    result = profile(pool, "category")

    assert result["distinct_count"] == 3
    assert result["uniqueness_percentage"] == 60.0


def test_top_values_disabled(pool: ConnectionPool) -> None:
    result = profile(pool, "category")

    assert result["top_values"] == []
    assert result["top_values_included"] is False


def test_value_distribution(pool: ConnectionPool) -> None:
    result = profile(
        pool,
        "category",
        include_top_values=True,
    )

    frequencies = {
        item["value"]: item["frequency"]
        for item in result["top_values"]
    }

    assert frequencies == {
        "A": 2,
        "B": 2,
        "C": 1,
    }


def test_distribution_percentage(
    pool: ConnectionPool,
) -> None:
    result = profile(
        pool,
        "category",
        include_top_values=True,
    )

    assert result["top_values"][0]["percentage"] == 40.0


def test_distribution_limit(pool: ConnectionPool) -> None:
    result = profile(
        pool,
        "category",
        include_top_values=True,
        top_values_limit=1,
    )

    assert len(result["top_values"]) == 1


def test_temporal_profile(pool: ConnectionPool) -> None:
    result = profile(pool, "recorded_date")

    assert result["category"] == "temporal"
    assert result["statistics"]["minimum"] == date(2026, 1, 1)
    assert result["statistics"]["maximum"] == date(2026, 1, 5)


def test_boolean_profile(pool: ConnectionPool) -> None:
    result = profile(
        pool,
        "active",
        include_top_values=True,
    )

    assert result["category"] == "boolean"
    assert result["distinct_count"] == 2

    frequencies = {
        item["value"]: item["frequency"]
        for item in result["top_values"]
    }

    assert frequencies == {
        True: 3,
        False: 2,
    }


def test_unsupported_type(pool: ConnectionPool) -> None:
    result = profile(
        pool,
        "metadata",
        include_top_values=True,
    )

    assert result["category"] == "other"
    assert result["distinct_count"] is None
    assert result["uniqueness_percentage"] is None
    assert result["top_values"] == []
    assert result["non_null_count"] == 5


def test_empty_table_profile(pool: ConnectionPool) -> None:
    result = profile(
        pool,
        "amount",
        table="empty_records",
    )

    assert result["total_rows"] == 0
    assert result["completeness_percentage"] is None
    assert result["uniqueness_percentage"] is None
    assert result["statistics"]["mean"] is None


@pytest.mark.parametrize(
    "column",
    [
        "",
        "unknown_column",
        'amount"; DROP TABLE records; --',
    ],
)
def test_invalid_column(
    pool: ConnectionPool,
    column: str,
) -> None:
    with pytest.raises(ValueError):
        profile(pool, column)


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
        profile(pool, "amount", schema=schema)


@pytest.mark.parametrize("limit", [0, -1, 1001])
def test_invalid_distribution_limit(
    pool: ConnectionPool,
    limit: int,
) -> None:
    with pytest.raises(ValueError):
        profile(
            pool,
            "category",
            top_values_limit=limit,
        )


def test_unknown_table(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError):
        profile(
            pool,
            "amount",
            table="unknown_table",
        )


def test_restricted_column(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError):
        profile(
            pool,
            "password_hash",
            schema="security_test",
            table="accounts",
        )


def test_accessible_column(pool: ConnectionPool) -> None:
    result = profile(
        pool,
        "username",
        schema="security_test",
        table="accounts",
    )

    assert result["total_rows"] == 1
    assert result["distinct_count"] == 1


def test_connection_recovery(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError):
        profile(pool, "invalid_column")

    assert profile(pool, "amount")["total_rows"] == 6