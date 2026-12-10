from datetime import datetime

import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.quality_report import (
    generate_data_quality_report,
)


def audit(pool: ConnectionPool, **overrides) -> dict:
    arguments = {
        "pool": pool,
        "settings": Settings(),
        "schema": "quality_test",
        **overrides,
    }

    return generate_data_quality_report(**arguments)


def test_table_audit(pool):
    result = audit(pool, table="customers")

    assert result["scope"] == "table"
    assert result["status"] == "completed"
    assert result["summary"]["audited_tables"] == 1


def test_schema_audit(pool):
    result = audit(pool, schema="public")

    assert result["scope"] == "schema"
    assert result["summary"]["audited_tables"] == 4


def test_audit_score(pool):
    result = audit(
        pool,
        table="customers",
        unique_columns_by_table={
            "customers": ["name"],
        },
    )

    assert result["summary"]["overall_score"] == 78.21
    assert result["summary"]["grade"] == "C"


def test_audit_findings(pool):
    result = audit(
        pool,
        unique_columns_by_table={
            "customers": ["name"],
        },
    )

    assert result["finding_summary"]["total_findings"] == 2

    types = {item["type"] for item in result["findings"]}

    assert types == {
        "missing_values",
        "duplicate_records",
    }


def test_audit_severity(pool):
    result = audit(
        pool,
        unique_columns_by_table={
            "customers": ["name"],
        },
    )

    assert result["finding_summary"]["high"] == 1
    assert result["finding_summary"]["medium"] == 1


def test_audit_total_rows(pool):
    result = audit(pool)

    assert result["summary"]["total_rows_audited"] == 8


def test_report_timestamp(pool):
    result = audit(pool)

    timestamp = datetime.fromisoformat(result["generated_at"])

    assert timestamp.tzinfo is not None


def test_table_limit(pool):
    result = audit(
        pool,
        schema="public",
        max_tables=2,
    )

    assert result["status"] == "partial"
    assert result["summary"]["total_tables"] == 4
    assert result["summary"]["attempted_tables"] == 2
    assert result["summary"]["skipped_tables"] == 2


def test_skipped_tables(pool):
    result = audit(
        pool,
        schema="public",
        max_tables=2,
    )

    assert len(result["skipped_tables"]) == 2


@pytest.mark.parametrize("schema", ["unknown_schema", "audit_private"])
def test_unavailable_schema(pool, schema):
    with pytest.raises(ValueError, match="Schema not found or inaccessible") as error:
        audit(pool, schema=schema)
    assert schema not in str(error.value)


def test_accessible_empty_schema(pool):
    result = audit(
        pool,
        schema="audit_empty",
    )

    assert result["status"] == "no_tables"
    assert result["summary"]["overall_score"] is None


def test_unknown_table(pool):
    with pytest.raises(ValueError):
        audit(
            pool,
            table="unknown_table",
        )


def test_empty_table_report(pool):
    result = audit(
        pool,
        schema="profiling_test",
        table="empty_records",
    )

    assert result["summary"]["overall_score"] is None
    assert result["summary"]["scored_tables"] == 0
    assert result["finding_summary"]["total_findings"] == 0


def test_table_error_isolation(pool):
    result = audit(
        pool,
        schema="public",
        unique_columns_by_table={
            "customers": ["unknown_column"],
        },
    )

    assert result["status"] == "partial"
    assert result["summary"]["failed_tables"] == 1
    assert result["summary"]["audited_tables"] == 3
    assert result["errors"][0]["table"] == "customers"


def test_all_tables_failed(pool):
    result = audit(
        pool,
        unique_columns_by_table={
            "customers": ["unknown_column"],
        },
    )

    assert result["status"] == "failed"
    assert result["summary"]["overall_score"] is None


def test_unknown_unique_mapping(pool):
    with pytest.raises(ValueError):
        audit(
            pool,
            unique_columns_by_table={
                "unknown_table": ["id"],
            },
        )


@pytest.mark.parametrize("limit", [0, -1, 51])
def test_invalid_table_limit(pool, limit):
    with pytest.raises(ValueError):
        audit(pool, max_tables=limit)


@pytest.mark.parametrize(
    "schema",
    ["pg_catalog", "information_schema"],
)
def test_system_schema_rejected(pool, schema):
    with pytest.raises(ValueError):
        audit(pool, schema=schema)


def test_schema_injection(pool):
    with pytest.raises(ValueError, match="Schema not found or inaccessible"):
        audit(pool, schema="public'; DROP SCHEMA public; --")


def test_invalid_weights(pool):
    with pytest.raises(ValueError):
        audit(
            pool,
            weights={"completeness": -10},
        )


def test_custom_weights(pool):
    result = audit(
        pool,
        unique_columns_by_table={
            "customers": ["name"],
        },
        weights={
            "completeness": 80,
            "uniqueness": 20,
            "referential_integrity": 0,
        },
    )

    assert result["summary"]["overall_score"] == 84.5


def test_no_raw_duplicate_samples(pool):
    result = audit(
        pool,
        unique_columns_by_table={
            "customers": ["name"],
        },
    )

    uniqueness = result["tables"][0]["metrics"]["uniqueness"]

    assert "groups" not in uniqueness


def test_findings_consistency(pool):
    result = audit(
        pool,
        unique_columns_by_table={
            "customers": ["name"],
        },
    )

    assert result["finding_summary"]["total_findings"] == len(result["findings"])


def test_audit_read_only(pool):
    before = audit(pool)

    audit(
        pool,
        unique_columns_by_table={
            "customers": ["name"],
        },
    )

    after = audit(pool)

    assert before["summary"] == after["summary"]


def test_connection_recovery(pool):
    audit(
        pool,
        unique_columns_by_table={
            "customers": ["invalid_column"],
        },
    )

    result = audit(pool)

    assert result["status"] == "completed"
