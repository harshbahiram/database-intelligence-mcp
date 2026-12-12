from database_mcp.contracts import Row

SEVERITY_ORDER = {
    "critical": 0,
    "high": 1,
    "medium": 2,
    "low": 3,
}


def classify_severity(percentage: float) -> str:
    """Classify the severity of a data quality issue."""

    if percentage >= 50:
        return "critical"

    if percentage >= 25:
        return "high"

    if percentage >= 10:
        return "medium"

    return "low"


def generate_quality_findings(report: dict) -> list[Row]:
    """Convert quality metrics into actionable findings."""

    findings = []

    schema = report["schema"]
    table = report["table"]
    metrics = report["metrics"]

    completeness = metrics["completeness"]
    total_cells = completeness["total_cells"]
    missing_cells = completeness["missing_cells"]

    if total_cells > 0 and missing_cells > 0:
        percentage = missing_cells / total_cells * 100

        findings.append(
            {
                "type": "missing_values",
                "schema": schema,
                "table": table,
                "severity": classify_severity(percentage),
                "affected_count": missing_cells,
                "affected_unit": "cells",
                "percentage": round(percentage, 2),
                "message": "Missing values were detected.",
                "recommendation": (
                    "Review missing values against business requirements "
                    "and correct incomplete records where appropriate."
                ),
            }
        )

    uniqueness = metrics["uniqueness"]
    total_rows = report["total_rows"]

    if uniqueness is not None and total_rows > 0:
        excess = uniqueness["excess_duplicate_rows"]

        if excess > 0:
            percentage = excess / total_rows * 100

            findings.append(
                {
                    "type": "duplicate_records",
                    "schema": schema,
                    "table": table,
                    "columns": uniqueness["columns"],
                    "severity": classify_severity(percentage),
                    "affected_count": excess,
                    "affected_unit": "rows",
                    "percentage": round(percentage, 2),
                    "message": "Duplicate business key values were detected.",
                    "recommendation": (
                        "Review duplicate groups and resolve duplicates "
                        "according to business rules. Consider a unique "
                        "constraint after validating the existing data."
                    ),
                }
            )

    integrity = metrics["referential_integrity"]

    for relationship in integrity["relationships"]:
        checked = relationship["checked_rows"]
        orphans = relationship["orphan_rows"]

        if checked == 0 or orphans == 0:
            continue

        percentage = orphans / checked * 100

        findings.append(
            {
                "type": "orphan_records",
                "schema": schema,
                "table": table,
                "constraint": relationship["constraint"],
                "severity": classify_severity(percentage),
                "affected_count": orphans,
                "affected_unit": "references",
                "percentage": round(percentage, 2),
                "message": "Invalid foreign key references were detected.",
                "recommendation": (
                    "Investigate invalid references and restore "
                    "referential integrity according to business rules."
                ),
            }
        )

    return sorted(
        findings,
        key=lambda item: SEVERITY_ORDER[item["severity"]],
    )


def summarize_findings(findings: list[dict]) -> Row:
    """Summarize findings by severity."""

    summary = {severity: 0 for severity in SEVERITY_ORDER}

    for finding in findings:
        summary[finding["severity"]] += 1

    return {
        "total_findings": len(findings),
        **summary,
    }
