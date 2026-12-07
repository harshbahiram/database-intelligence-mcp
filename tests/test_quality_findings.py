import pytest

from database_mcp.analyzers.quality_findings import (
    classify_severity,
    generate_quality_findings,
    summarize_findings,
)


@pytest.fixture
def quality_report():
    return {
        "schema": "public",
        "table": "customers",
        "total_rows": 10,
        "metrics": {
            "completeness": {
                "total_cells": 40,
                "missing_cells": 4,
            },
            "uniqueness": {
                "columns": ["email"],
                "excess_duplicate_rows": 3,
            },
            "referential_integrity": {
                "relationships": [
                    {
                        "constraint": "customer_region_fk",
                        "checked_rows": 10,
                        "orphan_rows": 5,
                    },
                ],
            },
        },
    }


@pytest.mark.parametrize(
    ("percentage", "expected"),
    [
        (0, "low"),
        (9.99, "low"),
        (10, "medium"),
        (24.99, "medium"),
        (25, "high"),
        (49.99, "high"),
        (50, "critical"),
        (100, "critical"),
    ],
)
def test_severity_classification(percentage, expected):
    assert classify_severity(percentage) == expected


def test_generate_all_findings(quality_report):
    findings = generate_quality_findings(quality_report)

    assert len(findings) == 3


def test_missing_value_finding(quality_report):
    findings = generate_quality_findings(quality_report)

    finding = next(
        item for item in findings
        if item["type"] == "missing_values"
    )

    assert finding["percentage"] == 10.0
    assert finding["affected_count"] == 4
    assert finding["severity"] == "medium"


def test_duplicate_finding(quality_report):
    findings = generate_quality_findings(quality_report)

    finding = next(
        item for item in findings
        if item["type"] == "duplicate_records"
    )

    assert finding["percentage"] == 30.0
    assert finding["severity"] == "high"
    assert finding["columns"] == ["email"]


def test_orphan_finding(quality_report):
    findings = generate_quality_findings(quality_report)

    finding = next(
        item for item in findings
        if item["type"] == "orphan_records"
    )

    assert finding["percentage"] == 50.0
    assert finding["severity"] == "critical"


def test_findings_priority(quality_report):
    findings = generate_quality_findings(quality_report)

    assert [
        finding["severity"]
        for finding in findings
    ] == ["critical", "high", "medium"]


def test_findings_have_recommendations(quality_report):
    findings = generate_quality_findings(quality_report)

    assert all(
        finding["recommendation"]
        for finding in findings
    )


def test_finding_summary(quality_report):
    findings = generate_quality_findings(quality_report)

    assert summarize_findings(findings) == {
        "total_findings": 3,
        "critical": 1,
        "high": 1,
        "medium": 1,
        "low": 0,
    }


def test_empty_findings_summary():
    assert summarize_findings([]) == {
        "total_findings": 0,
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
    }


def test_clean_table(quality_report):
    metrics = quality_report["metrics"]

    metrics["completeness"]["missing_cells"] = 0
    metrics["uniqueness"]["excess_duplicate_rows"] = 0
    metrics["referential_integrity"]["relationships"][0][
        "orphan_rows"
    ] = 0

    assert generate_quality_findings(quality_report) == []


def test_uniqueness_not_evaluated(quality_report):
    quality_report["metrics"]["uniqueness"] = None

    findings = generate_quality_findings(quality_report)

    assert not any(
        item["type"] == "duplicate_records"
        for item in findings
    )


def test_empty_dataset(quality_report):
    quality_report["total_rows"] = 0

    metrics = quality_report["metrics"]

    metrics["completeness"] = {
        "total_cells": 0,
        "missing_cells": 0,
    }

    metrics["uniqueness"]["excess_duplicate_rows"] = 0
    metrics["referential_integrity"]["relationships"] = []

    assert generate_quality_findings(quality_report) == []


def test_finding_scope(quality_report):
    findings = generate_quality_findings(quality_report)

    assert all(
        item["schema"] == "public"
        and item["table"] == "customers"
        for item in findings
    )