import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.quality_score import score_table_quality
from database_mcp.database.schema import get_relationships


def score(
    pool: ConnectionPool,
    **overrides,
) -> dict:
    arguments = {
        "pool": pool,
        "settings": Settings(),
        "schema": "quality_test",
        "table": "customers",
        **overrides,
    }

    return score_table_quality(**arguments)


def test_completeness_score(pool):
    result = score(pool)

    assert result["overall_score"] == 90.0
    assert result["grade"] == "A"
    assert result["evaluated_dimensions"] == 1


def test_uniqueness_score(pool):
    result = score(
        pool,
        unique_columns=["name"],
    )

    assert result["dimensions"]["uniqueness"]["score"] == 62.5


def test_combined_score(pool):
    result = score(
        pool,
        unique_columns=["name"],
    )

    assert result["overall_score"] == 78.21
    assert result["grade"] == "C"


def test_unique_identifier(pool):
    result = score(
        pool,
        unique_columns=["id"],
    )

    assert result["dimensions"]["uniqueness"]["score"] == 100.0


def test_selected_columns(pool):
    result = score(
        pool,
        columns=["email", "city"],
    )

    assert result["overall_score"] == 75.0


def test_missing_relationships(pool):
    result = score(pool)

    dimension = result["dimensions"]["referential_integrity"]

    assert dimension["score"] is None
    assert dimension["included"] is False


def test_declared_foreign_key_integrity(pool):
    result = score(
        pool,
        schema="public",
        table="orders",
    )

    assert result["dimensions"]["referential_integrity"]["score"] == 100.0

    metrics = result["metrics"]["referential_integrity"]

    assert metrics["relationships_checked"] == 1
    assert metrics["orphan_references"] == 0


def test_integrity_disabled(pool):
    result = score(
        pool,
        schema="public",
        table="orders",
        include_integrity=False,
    )

    assert result["dimensions"]["referential_integrity"]["score"] is None
    assert result["metrics"]["referential_integrity"]["evaluated"] is False


def test_custom_weights(pool):
    result = score(
        pool,
        unique_columns=["name"],
        weights={
            "completeness": 80,
            "uniqueness": 20,
            "referential_integrity": 0,
        },
    )

    assert result["overall_score"] == 84.5


def test_empty_table(pool):
    result = score(
        pool,
        schema="profiling_test",
        table="empty_records",
        unique_columns=["id"],
    )

    assert result["total_rows"] == 0
    assert result["overall_score"] is None


def test_duplicate_summary(pool):
    result = score(
        pool,
        unique_columns=["name"],
    )

    metrics = result["metrics"]["uniqueness"]

    assert metrics["duplicate_groups"] == 2
    assert metrics["affected_rows"] == 5
    assert metrics["excess_duplicate_rows"] == 3


def test_no_raw_duplicate_samples(pool):
    result = score(
        pool,
        unique_columns=["name"],
    )

    assert "groups" not in result["metrics"]["uniqueness"]


def test_invalid_table(pool):
    with pytest.raises(ValueError):
        score(pool, table="unknown_table")


def test_invalid_unique_columns(pool):
    with pytest.raises(ValueError):
        score(
            pool,
            unique_columns=["unknown_column"],
        )


def test_empty_unique_columns(pool):
    with pytest.raises(ValueError):
        score(
            pool,
            unique_columns=[],
        )


def test_restricted_column(pool):
    with pytest.raises(ValueError):
        score(
            pool,
            schema="security_test",
            table="accounts",
            unique_columns=["api_key"],
        )


def test_invalid_weights(pool):
    with pytest.raises(ValueError):
        score(
            pool,
            weights={"completeness": -10},
        )


def test_relationship_match_type(pool):
    relationships = get_relationships(pool, "public")

    assert relationships
    assert all(relationship["match_type"] == "simple" for relationship in relationships)


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        score(pool, columns=["invalid_column"])

    assert score(pool)["overall_score"] == 90.0
