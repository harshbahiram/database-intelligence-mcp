from collections import Counter

from database_mcp.contracts import Row


def summarize_audit(
    sections: dict,
    errors: list[dict],
) -> Row:
    """Summarize audit execution and reported findings."""

    findings: Counter[str] = Counter()
    section_statuses: Counter[str] = Counter()

    for name, section in sections.items():
        section_statuses[section["status"]] += 1

        if section["status"] in {"failed", "not_evaluated"}:
            continue

        result = section["result"]

        if name == "health":
            findings[name] = result["health"]["finding_count"]

        elif name == "performance":
            findings[name] = result["summary"]["total_recommendations"]

        elif name == "data_quality":
            findings[name] = result["finding_summary"]["total_findings"]

        elif name == "maintenance":
            findings[name] = result["summary"]["total_findings"] + len(
                result["configuration_findings"]
            )

        elif name in {"storage", "connections", "locks"}:
            findings[name] = result["finding_count"]

    total = len(sections)
    failed = section_statuses["failed"]
    partial = section_statuses["partial"]
    completed = section_statuses["completed"]
    not_evaluated = section_statuses["not_evaluated"]

    if not_evaluated == total:
        status = "not_evaluated"

    elif failed == total:
        status = "failed"

    elif failed or partial or not_evaluated:
        status = "partial"

    else:
        status = "completed"

    health = sections.get("health", {}).get("result") or {}
    quality = sections.get("data_quality", {}).get("result") or {}

    return {
        "status": status,
        "total_sections": total,
        "completed_sections": completed,
        "partial_sections": partial,
        "failed_sections": failed,
        "not_evaluated_sections": not_evaluated,
        "total_findings": sum(findings.values()),
        "findings_by_section": dict(findings),
        "database_health": health.get("health", {}).get("status"),
        "data_quality_score": quality.get("summary", {}).get("overall_score"),
        "error_count": len(errors),
    }
