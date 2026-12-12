import pytest

from database_mcp.config import Settings
from database_mcp.database.audit import (
    AVAILABLE_SECTIONS,
    DEFAULT_SECTIONS,
    generate_audit_report,
    validate_sections,
)


def audit(pool, **overrides):
    arguments = {
        "pool": pool,
        "settings": Settings(),
        **overrides,
    }

    return generate_audit_report(**arguments)


def test_default_sections():
    assert validate_sections(None) == list(DEFAULT_SECTIONS)


def test_custom_sections():
    assert validate_sections(["health", "storage"]) == ["health", "storage"]


def test_empty_sections():
    with pytest.raises(ValueError):
        validate_sections([])


def test_duplicate_sections():
    with pytest.raises(ValueError):
        validate_sections(["health", "health"])


def test_unknown_section():
    with pytest.raises(ValueError):
        validate_sections(["invalid"])


def test_data_quality_not_default():
    assert "data_quality" not in DEFAULT_SECTIONS
    assert "data_quality" in AVAILABLE_SECTIONS


def test_default_audit(pool):
    result = audit(pool)

    assert result["status"] == "completed"
    assert result["summary"]["total_sections"] == 8
    assert result["summary"]["failed_sections"] == 0


def test_full_audit(pool):
    result = audit(
        pool,
        sections=list(AVAILABLE_SECTIONS),
    )

    assert result["status"] == "completed"
    assert result["summary"]["total_sections"] == 9


def test_report_metadata(pool):
    result = audit(pool, sections=["schema"])

    assert result["report_type"] == ("database_intelligence_audit")
    assert result["database"] == Settings().db_name
    assert result["generated_at"]
    assert result["duration_ms"] >= 0


def test_schema_section(pool):
    result = audit(pool, sections=["schema"])

    schema = result["sections"]["schema"]["result"]

    assert schema["table_count"] == 4
    assert schema["relationship_count"] == 3


def test_health_section(pool):
    result = audit(pool, sections=["health"])

    assert result["summary"]["database_health"] in {
        "healthy",
        "warning",
        "critical",
    }


def test_storage_section(pool):
    result = audit(pool, sections=["storage"])

    storage = result["sections"]["storage"]["result"]

    assert storage["database_size_bytes"] > 0


def test_performance_section(pool):
    result = audit(pool, sections=["performance"])

    performance = result["sections"]["performance"]["result"]

    assert performance["summary"]["total_recommendations"] >= 0


def test_data_quality_section(pool):
    result = audit(
        pool,
        sections=["data_quality"],
        schema="quality_test",
        unique_columns_by_table={"customers": ["email"]},
    )

    assert result["status"] == "completed"
    assert result["summary"]["data_quality_score"] is not None


@pytest.mark.parametrize("schema", ["audit_missing", "audit_private"])
def test_unavailable_scope_precedes_aggregation(pool, schema, monkeypatch):
    monkeypatch.setattr(
        "database_mcp.database.audit.get_database_health",
        lambda _: pytest.fail("handler ran for an unavailable scope"),
    )
    with pytest.raises(ValueError, match="Schema not found or inaccessible") as error:
        audit(pool, schema=schema, sections=["health"])
    assert schema not in str(error.value)


@pytest.mark.parametrize(
    "sections,expected",
    [
        (["schema", "data_quality"], "not_evaluated"),
        (["schema", "health"], "partial"),
    ],
)
def test_empty_audit_scope(pool, sections, expected):
    result = audit(pool, schema="audit_empty", sections=sections)
    assert result["status"] == expected
    assert result["scope_status"] == "empty"
    assert result["sections"]["schema"]["status"] == "not_evaluated"
    assert result["summary"]["not_evaluated_sections"] == len(sections) - ("health" in sections)


@pytest.mark.parametrize("schema", ["public", "quality_test"])
def test_invalid_quality_configuration_fails_before_sections(pool, schema, monkeypatch):
    monkeypatch.setattr(
        "database_mcp.database.audit.get_database_health",
        lambda _: pytest.fail("section ran before validation"),
    )
    with pytest.raises(ValueError, match="invalid or inaccessible"):
        audit(
            pool,
            schema=schema,
            sections=["health", "data_quality"],
            unique_columns_by_table={"customers": ["unknown_column"]},
        )


def test_connections_section(pool):
    result = audit(pool, sections=["connections"])

    connections = result["sections"]["connections"]["result"]

    assert connections["summary"]["total_connections"] >= 0


def test_maintenance_section(pool):
    result = audit(pool, sections=["maintenance"])

    maintenance = result["sections"]["maintenance"]["result"]

    assert maintenance["summary"]["total_tables"] == 4


def test_locks_section(pool):
    result = audit(pool, sections=["locks"])

    locks = result["sections"]["locks"]["result"]

    assert locks["summary"]["total_locks"] >= 0


def test_diagram_section(pool):
    result = audit(pool, sections=["diagram"])

    diagram = result["sections"]["diagram"]["result"]

    assert diagram["diagram"].startswith("erDiagram")
    assert diagram["included_tables"] == 4


def test_diagram_table_limit(pool):
    result = audit(
        pool,
        sections=["diagram"],
        max_tables=2,
    )

    diagram = result["sections"]["diagram"]["result"]

    assert diagram["included_tables"] == 2
    assert diagram["truncated"] is True


def test_schema_output_limit(pool):
    result = audit(
        pool,
        sections=["schema"],
        limit=2,
    )

    schema = result["sections"]["schema"]["result"]

    assert len(schema["tables"]) == 2
    assert schema["table_count"] == 4
    assert schema["tables_truncated"] is True


@pytest.mark.parametrize("max_tables", [0, -1, 51])
def test_invalid_max_tables(pool, max_tables):
    with pytest.raises(ValueError):
        audit(pool, max_tables=max_tables)


@pytest.mark.parametrize("limit", [0, -1, 10001])
def test_invalid_limit(pool, limit):
    with pytest.raises(ValueError):
        audit(pool, limit=limit)


@pytest.mark.parametrize(
    "schema",
    ["pg_catalog", "information_schema", "pg_toast"],
)
def test_system_schema_rejected(pool, schema):
    with pytest.raises(ValueError):
        audit(pool, schema=schema)


def test_uniqueness_requires_quality_section(pool):
    with pytest.raises(ValueError):
        audit(
            pool,
            sections=["schema"],
            unique_columns_by_table={"customers": ["email"]},
        )


def test_partial_failure(pool, monkeypatch):
    def fail(_pool):
        raise RuntimeError("Internal database error")

    monkeypatch.setattr(
        "database_mcp.database.audit.get_database_health",
        fail,
    )

    result = audit(
        pool,
        sections=["health", "schema"],
    )

    assert result["status"] == "partial"
    assert result["summary"]["failed_sections"] == 1
    assert result["summary"]["completed_sections"] == 1


def test_complete_failure(pool, monkeypatch):
    def fail(_pool):
        raise RuntimeError("Internal database error")

    monkeypatch.setattr(
        "database_mcp.database.audit.get_database_health",
        fail,
    )

    result = audit(pool, sections=["health"])

    assert result["status"] == "failed"
    assert result["sections"]["health"]["result"] is None


def test_sensitive_errors_sanitized(pool, monkeypatch):
    def fail(_pool):
        raise RuntimeError("sensitive-test-value")

    monkeypatch.setattr(
        "database_mcp.database.audit.get_database_health",
        fail,
    )

    result = audit(pool, sections=["health"])

    assert "sensitive-test-value" not in str(result)


def test_section_duration(pool):
    result = audit(
        pool,
        sections=["schema", "health"],
    )

    for section in result["sections"].values():
        assert section["duration_ms"] >= 0


def test_summary_consistency(pool):
    result = audit(
        pool,
        sections=["schema", "health", "storage"],
    )

    summary = result["summary"]

    assert summary["total_sections"] == (
        summary["completed_sections"] + summary["partial_sections"] + summary["failed_sections"]
    )


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        audit(pool, sections=["invalid"])

    result = audit(pool, sections=["schema"])

    assert result["status"] == "completed"
