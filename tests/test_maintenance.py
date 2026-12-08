import pytest

from database_mcp.config import Settings
from database_mcp.database.maintenance import (
    analyze_table_maintenance,
)


def maintenance(pool, **overrides):
    arguments = {
        "pool": pool,
        "settings": Settings(),
        **overrides,
    }

    return analyze_table_maintenance(**arguments)


def test_public_schema(pool):
    result = maintenance(pool)

    assert result["schema"] == "public"
    assert result["summary"]["total_tables"] == 4


def test_specific_table(pool):
    result = maintenance(
        pool,
        table="customers",
    )

    assert result["summary"]["total_tables"] == 1
    assert result["tables"][0]["table"] == "customers"


def test_tuple_metrics(pool):
    result = maintenance(pool)

    for table in result["tables"]:
        assert table["live_tuples"] >= 0
        assert table["dead_tuples"] >= 0


def test_modification_metrics(pool):
    result = maintenance(pool)

    for table in result["tables"]:
        assert table["modified_since_analyze"] >= 0
        assert table["inserted_since_vacuum"] >= 0


def test_vacuum_history(pool):
    result = maintenance(pool)

    for table in result["tables"]:
        assert "last_vacuum" in table
        assert "last_autovacuum" in table
        assert table["vacuum_count"] >= 0
        assert table["autovacuum_count"] >= 0


def test_analyze_history(pool):
    result = maintenance(pool)

    for table in result["tables"]:
        assert "last_analyze" in table
        assert "last_autoanalyze" in table
        assert table["analyze_count"] >= 0
        assert table["autoanalyze_count"] >= 0


def test_autovacuum_configuration(pool):
    configuration = maintenance(pool)["configuration"]

    assert isinstance(
        configuration["autovacuum_enabled"],
        bool,
    )

    assert configuration["vacuum_threshold"] >= 0
    assert configuration["vacuum_scale_factor"] >= 0
    assert configuration["analyze_threshold"] >= 0
    assert configuration["analyze_scale_factor"] >= 0


def test_maintenance_status(pool):
    result = maintenance(pool)

    for table in result["tables"]:
        assert table["maintenance"]["status"] in {
            "healthy",
            "warning",
            "review",
        }


def test_summary_consistency(pool):
    summary = maintenance(pool)["summary"]

    assert summary["total_tables"] == (
        summary["healthy_tables"]
        + summary["warning_tables"]
        + summary["review_tables"]
    )


def test_dead_tuple_ratio_range(pool):
    result = maintenance(pool)

    for table in result["tables"]:
        ratio = table["maintenance"][
            "dead_tuple_percentage"
        ]

        assert ratio is None or 0 <= ratio <= 100


def test_result_limit(pool):
    result = maintenance(pool, limit=2)

    assert result["returned_tables"] == 2
    assert result["truncated"] is True
    assert result["summary"]["total_tables"] == 4


def test_result_not_truncated(pool):
    result = maintenance(pool, limit=10)

    assert result["truncated"] is False


def test_unknown_schema(pool):
    result = maintenance(
        pool,
        schema="unknown_schema",
    )

    assert result["summary"]["total_tables"] == 0
    assert result["tables"] == []


def test_unknown_table(pool):
    with pytest.raises(ValueError):
        maintenance(
            pool,
            table="unknown_table",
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
        maintenance(pool, schema=schema)


@pytest.mark.parametrize("limit", [0, -1, 10001])
def test_invalid_limit(pool, limit):
    with pytest.raises(ValueError):
        maintenance(pool, limit=limit)


def test_schema_injection(pool):
    result = maintenance(
        pool,
        schema="public'; DROP SCHEMA public; --",
    )

    assert result["tables"] == []


def test_table_injection(pool):
    with pytest.raises(ValueError):
        maintenance(
            pool,
            table="customers'; DROP TABLE customers; --",
        )


def test_restricted_table(pool):
    result = maintenance(
        pool,
        schema="security_test",
    )

    assert result["summary"]["total_tables"] == 0


def test_restricted_specific_table(pool):
    with pytest.raises(ValueError):
        maintenance(
            pool,
            schema="security_test",
            table="accounts",
        )


def test_findings_consistency(pool):
    result = maintenance(pool, limit=100)

    total = sum(
        table["maintenance"]["finding_count"]
        for table in result["tables"]
    )

    assert result["summary"]["total_findings"] == total


def test_maintenance_priority_order(pool):
    result = maintenance(pool)

    priority = {
        "warning": 0,
        "review": 1,
        "healthy": 2,
    }

    values = [
        priority[table["maintenance"]["status"]]
        for table in result["tables"]
    ]

    assert values == sorted(values)


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        maintenance(pool, table="invalid_table")

    assert maintenance(pool)["summary"]["total_tables"] == 4