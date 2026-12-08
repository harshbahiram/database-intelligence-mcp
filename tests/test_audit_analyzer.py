import pytest

from database_mcp.analyzers.audit import summarize_audit


def section(result, status="completed"):
    return {
        "status": status,
        "result": result,
    }


def test_empty_audit():
    result = summarize_audit({}, [])

    assert result["status"] == "not_evaluated"
    assert result["total_sections"] == 0


def test_completed_audit():
    result = summarize_audit(
        {"schema": section({})},
        [],
    )

    assert result["status"] == "completed"
    assert result["completed_sections"] == 1


def test_failed_audit():
    result = summarize_audit(
        {"schema": section(None, "failed")},
        [{"section": "schema"}],
    )

    assert result["status"] == "failed"
    assert result["failed_sections"] == 1
    assert result["error_count"] == 1


def test_partial_audit():
    sections = {
        "schema": section({}),
        "storage": section(None, "failed"),
    }

    result = summarize_audit(
        sections,
        [{"section": "storage"}],
    )

    assert result["status"] == "partial"
    assert result["completed_sections"] == 1
    assert result["failed_sections"] == 1


def test_partial_section():
    sections = {
        "data_quality": section(
            {
                "summary": {"overall_score": 85},
                "finding_summary": {"total_findings": 2},
            },
            "partial",
        )
    }

    result = summarize_audit(sections, [])

    assert result["status"] == "partial"
    assert result["partial_sections"] == 1


def test_health_summary():
    sections = {
        "health": section(
            {
                "health": {
                    "status": "warning",
                    "finding_count": 2,
                }
            }
        )
    }

    result = summarize_audit(sections, [])

    assert result["database_health"] == "warning"
    assert result["total_findings"] == 2


def test_quality_score():
    sections = {
        "data_quality": section(
            {
                "summary": {"overall_score": 92.5},
                "finding_summary": {"total_findings": 1},
            }
        )
    }

    result = summarize_audit(sections, [])

    assert result["data_quality_score"] == 92.5


def test_performance_findings():
    sections = {"performance": section({"summary": {"total_recommendations": 4}})}

    result = summarize_audit(sections, [])

    assert result["total_findings"] == 4


@pytest.mark.parametrize(
    "name",
    ["storage", "connections", "locks"],
)
def test_operational_findings(name):
    result = summarize_audit(
        {name: section({"finding_count": 3})},
        [],
    )

    assert result["findings_by_section"][name] == 3


def test_maintenance_findings():
    sections = {
        "maintenance": section(
            {
                "summary": {"total_findings": 3},
                "configuration_findings": [{"type": "autovacuum_disabled"}],
            }
        )
    }

    result = summarize_audit(sections, [])

    assert result["total_findings"] == 4


def test_total_findings():
    sections = {
        "storage": section({"finding_count": 2}),
        "connections": section({"finding_count": 3}),
        "locks": section({"finding_count": 1}),
    }

    result = summarize_audit(sections, [])

    assert result["total_findings"] == 6


def test_missing_health_score():
    result = summarize_audit(
        {"schema": section({})},
        [],
    )

    assert result["database_health"] is None
    assert result["data_quality_score"] is None


def test_failed_section_excluded():
    result = summarize_audit(
        {"health": section(None, "failed")},
        [{"section": "health"}],
    )

    assert result["total_findings"] == 0
    assert result["database_health"] is None
