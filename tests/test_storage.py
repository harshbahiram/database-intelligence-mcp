import pytest

from database_mcp.config import Settings
from database_mcp.database.storage import get_database_size


def storage(pool, **overrides):
    arguments = {
        "pool": pool,
        "settings": Settings(),
        **overrides,
    }

    return get_database_size(**arguments)


def test_database_size(pool):
    result = storage(pool)

    assert result["database"] == Settings().db_name
    assert result["database_size_bytes"] > 0
    assert result["database_size"]


def test_public_schema_storage(pool):
    result = storage(pool, schema="public")

    assert result["summary"]["table_count"] == 4


def test_storage_metrics(pool):
    result = storage(pool)

    summary = result["summary"]

    assert summary["table_size_bytes"] >= 0
    assert summary["index_size_bytes"] >= 0
    assert summary["toast_size_bytes"] >= 0
    assert summary["total_size_bytes"] > 0


def test_storage_consistency(pool):
    result = storage(pool, schema="public")

    summary = result["summary"]

    assert summary["total_size_bytes"] == (
        summary["table_size_bytes"]
        + summary["index_size_bytes"]
    )


def test_schema_filter(pool):
    result = storage(pool, schema="public")

    assert all(
        table["schema"] == "public"
        for table in result["largest_tables"]
    )


def test_largest_tables_order(pool):
    result = storage(pool)

    sizes = [
        table["total_size_bytes"]
        for table in result["largest_tables"]
    ]

    assert sizes == sorted(sizes, reverse=True)


def test_result_limit(pool):
    result = storage(
        pool,
        schema="public",
        limit=2,
    )

    assert result["returned_tables"] == 2
    assert result["truncated"] is True
    assert result["summary"]["table_count"] == 4


def test_result_not_truncated(pool):
    result = storage(
        pool,
        schema="public",
        limit=10,
    )

    assert result["truncated"] is False


def test_unknown_schema(pool):
    result = storage(
        pool,
        schema="unknown_schema",
    )

    assert result["summary"]["table_count"] == 0
    assert result["largest_tables"] == []


def test_schema_summary(pool):
    result = storage(pool, schema="public")

    assert len(result["schemas"]) == 1
    assert result["schemas"][0]["schema"] == "public"


def test_schema_summary_consistency(pool):
    result = storage(pool)

    total = sum(
        item["total_size_bytes"]
        for item in result["schemas"]
    )

    assert total == result["summary"]["total_size_bytes"]


def test_system_schemas_excluded(pool):
    result = storage(pool)

    assert all(
        not item["schema"].startswith("pg_")
        and item["schema"] != "information_schema"
        for item in result["schemas"]
    )


@pytest.mark.parametrize(
    "schema",
    [
        "pg_catalog",
        "information_schema",
        "pg_toast",
    ],
)
def test_system_schema_rejected(pool, schema):
    with pytest.raises(ValueError):
        storage(pool, schema=schema)


def test_schema_injection(pool):
    result = storage(
        pool,
        schema="public'; DROP SCHEMA public; --",
    )

    assert result["summary"]["table_count"] == 0


@pytest.mark.parametrize("limit", [0, -1, 1001])
def test_invalid_limit(pool, limit):
    with pytest.raises(ValueError):
        storage(pool, limit=limit)


def test_restricted_table_excluded(pool):
    result = storage(
        pool,
        schema="security_test",
    )

    assert result["summary"]["table_count"] == 0


def test_storage_percentage(pool):
    result = storage(pool, schema="public")

    assert result["analyzed_storage_percentage"] >= 0


def test_human_readable_sizes(pool):
    result = storage(pool, schema="public")

    for table in result["largest_tables"]:
        assert table["table_size"]
        assert table["index_size"]
        assert table["total_size"]
        assert table["toast_size"]


def test_findings_consistency(pool):
    result = storage(pool)

    assert result["finding_count"] >= len(
        result["findings"]
    )


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        storage(pool, schema="pg_catalog")

    assert storage(pool)["database_size_bytes"] > 0
    