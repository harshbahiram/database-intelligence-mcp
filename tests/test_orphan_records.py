import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.data_quality import detect_orphan_records


def detect(
    pool: ConnectionPool,
    **overrides,
) -> dict:
    arguments = {
        "pool": pool,
        "settings": Settings(),
        "source_schema": "orphan_test",
        "source_table": "orders",
        "source_columns": ["customer_id"],
        "target_schema": "orphan_test",
        "target_table": "customers",
        "target_columns": ["id"],
        **overrides,
    }

    return detect_orphan_records(**arguments)


def detect_composite(
    pool: ConnectionPool,
    **overrides,
) -> dict:
    arguments = {
        "source_table": "inventory",
        "source_columns": ["region_id", "warehouse_id"],
        "target_table": "warehouses",
        "target_columns": ["region_id", "warehouse_id"],
        **overrides,
    }

    return detect(pool, **arguments)


def test_single_column_orphans(
    pool: ConnectionPool,
) -> None:
    result = detect(pool)

    assert result["total_rows"] == 6
    assert result["checked_rows"] == 5
    assert result["orphan_rows"] == 2
    assert result["valid_rows"] == 3
    assert result["orphan_percentage"] == 40.0


def test_orphan_sample_values(
    pool: ConnectionPool,
) -> None:
    result = detect(pool)

    values = {row["customer_id"] for row in result["samples"]}

    assert values == {99, 100}


def test_null_reference_skipped(
    pool: ConnectionPool,
) -> None:
    result = detect(pool)

    assert result["skipped_null_rows"] == 1


def test_composite_simple_match(
    pool: ConnectionPool,
) -> None:
    result = detect_composite(pool)

    assert result["total_rows"] == 8
    assert result["checked_rows"] == 5
    assert result["orphan_rows"] == 2
    assert result["skipped_null_rows"] == 3
    assert result["orphan_percentage"] == 40.0


def test_composite_full_match(
    pool: ConnectionPool,
) -> None:
    result = detect_composite(
        pool,
        match_type="full",
    )

    assert result["checked_rows"] == 7
    assert result["orphan_rows"] == 4
    assert result["skipped_null_rows"] == 1
    assert result["orphan_percentage"] == 57.14


def test_composite_orphan_values(
    pool: ConnectionPool,
) -> None:
    result = detect_composite(pool)

    values = {(row["region_id"], row["warehouse_id"]) for row in result["samples"]}

    assert values == {(2, 20), (99, 99)}


def test_full_match_partial_nulls(
    pool: ConnectionPool,
) -> None:
    result = detect_composite(
        pool,
        match_type="full",
    )

    values = {(row["region_id"], row["warehouse_id"]) for row in result["samples"]}

    assert (None, 10) in values
    assert (1, None) in values
    assert (None, None) not in values


def test_valid_foreign_key_relationship(
    pool: ConnectionPool,
) -> None:
    result = detect(
        pool,
        source_schema="public",
        target_schema="public",
    )

    assert result["orphan_rows"] == 0
    assert result["samples"] == []


def test_empty_source_table(
    pool: ConnectionPool,
) -> None:
    result = detect(
        pool,
        source_schema="performance_test",
        source_table="events",
        source_columns=["user_id"],
    )

    assert result["total_rows"] == 0
    assert result["orphan_rows"] == 0
    assert result["orphan_percentage"] is None


def test_sample_limit(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, limit=1)

    assert result["orphan_rows"] == 2
    assert result["returned_samples"] == 1
    assert result["truncated"] is True


def test_exact_sample_limit(
    pool: ConnectionPool,
) -> None:
    result = detect(pool, limit=2)

    assert result["returned_samples"] == 2
    assert result["truncated"] is False


def test_mismatched_column_counts(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(
            pool,
            source_columns=["id", "customer_id"],
        )


def test_empty_column_lists(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(
            pool,
            source_columns=[],
            target_columns=[],
        )


def test_duplicate_column_names(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(
            pool,
            source_columns=["customer_id", "customer_id"],
            target_columns=["id", "id"],
        )


@pytest.mark.parametrize(
    "overrides",
    [
        {"source_table": "unknown_table"},
        {"target_table": "unknown_table"},
        {"source_columns": ["unknown_column"]},
        {"target_columns": ["unknown_column"]},
        {"source_schema": "unknown_schema"},
        {"target_schema": "unknown_schema"},
        {"source_schema": "pg_catalog"},
        {"target_schema": "information_schema"},
        {"source_table": "orders; DROP TABLE customers;"},
        {"target_columns": ['id"; DROP TABLE customers; --']},
    ],
)
def test_invalid_relationship(
    pool: ConnectionPool,
    overrides: dict,
) -> None:
    with pytest.raises(ValueError):
        detect(pool, **overrides)


@pytest.mark.parametrize(
    "limit",
    [0, -1, 1001],
)
def test_invalid_limit(
    pool: ConnectionPool,
    limit: int,
) -> None:
    with pytest.raises(ValueError):
        detect(pool, limit=limit)


def test_invalid_match_type(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(pool, match_type="unknown")


def test_restricted_source_column(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(
            pool,
            source_schema="security_test",
            source_table="accounts",
            source_columns=["password_hash"],
        )


def test_restricted_target_column(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(
            pool,
            target_schema="security_test",
            target_table="accounts",
            target_columns=["api_key"],
        )


def test_summary_consistency(
    pool: ConnectionPool,
) -> None:
    result = detect(pool)

    assert result["total_rows"] == (result["checked_rows"] + result["skipped_null_rows"])

    assert result["checked_rows"] == (result["valid_rows"] + result["orphan_rows"])


def test_connection_recovery(
    pool: ConnectionPool,
) -> None:
    with pytest.raises(ValueError):
        detect(
            pool,
            source_columns=["invalid_column"],
        )

    result = detect(pool)

    assert result["orphan_rows"] == 2
