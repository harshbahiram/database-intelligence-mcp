from collections import Counter
from collections.abc import Iterable
from heapq import nsmallest

from database_mcp.analyzers.health import calculate_ratio
from database_mcp.contracts import Row


def analyze_table_maintenance(table: dict) -> Row:
    """Evaluate estimated table maintenance requirements."""

    live = table["live_tuples"]
    dead = table["dead_tuples"]
    modified = table["modified_since_analyze"]

    dead_ratio = calculate_ratio(dead, live + dead)

    modification_ratio = calculate_ratio(
        modified,
        live,
    )

    findings = []

    if dead >= 1000 and dead_ratio is not None and dead_ratio >= 20:
        findings.append(
            {
                "type": "high_dead_tuple_ratio",
                "severity": "warning",
                "message": ("The table has a high estimated dead tuple ratio."),
                "recommendation": (
                    "Review autovacuum activity and consider manual VACUUM if appropriate."
                ),
            }
        )

    if modified >= 1000 and (modification_ratio is None or modification_ratio >= 20):
        findings.append(
            {
                "type": "potentially_stale_statistics",
                "severity": "warning",
                "message": ("Significant modifications have occurred since the last ANALYZE."),
                "recommendation": ("Review query planner statistics and consider running ANALYZE."),
            }
        )

    if live >= 1000 and table["last_vacuum"] is None and table["last_autovacuum"] is None:
        findings.append(
            {
                "type": "no_recorded_vacuum",
                "severity": "info",
                "message": "No VACUUM history is available.",
                "recommendation": (
                    "Review table maintenance history and autovacuum configuration."
                ),
            }
        )

    if live >= 1000 and table["last_analyze"] is None and table["last_autoanalyze"] is None:
        findings.append(
            {
                "type": "no_recorded_analyze",
                "severity": "info",
                "message": "No ANALYZE history is available.",
                "recommendation": ("Verify whether table statistics have been collected."),
            }
        )

    if any(finding["severity"] == "warning" for finding in findings):
        status = "warning"

    elif findings:
        status = "review"

    else:
        status = "healthy"

    return {
        "status": status,
        "dead_tuple_percentage": dead_ratio,
        "modification_percentage": modification_ratio,
        "finding_count": len(findings),
        "findings": findings,
    }


def maintenance_page(rows: Iterable[Row], limit: int) -> tuple[list[Row], Row]:
    counts: Counter[str] = Counter()
    totals: Counter[str] = Counter()
    order = {"warning": 0, "review": 1, "healthy": 2}

    def observations():
        for row in rows:
            metrics = analyze_table_maintenance(row)
            counts[metrics["status"]] += 1
            totals["live"] += row["live_tuples"]
            totals["dead"] += row["dead_tuples"]
            totals["findings"] += metrics["finding_count"]
            yield {**row, "maintenance": metrics}

    tables = nsmallest(
        limit,
        observations(),
        key=lambda row: (order[row["maintenance"]["status"]], -row["dead_tuples"], row["table"]),
    )
    return tables, {
        "total_tables": counts.total(),
        "healthy_tables": counts["healthy"],
        "warning_tables": counts["warning"],
        "review_tables": counts["review"],
        "total_live_tuples": totals["live"],
        "total_dead_tuples": totals["dead"],
        "overall_dead_tuple_percentage": calculate_ratio(
            totals["dead"], totals["dead"] + totals["live"]
        ),
        "total_findings": totals["findings"],
    }


def summarize_maintenance(tables: list[dict]) -> Row:
    """Aggregate table maintenance indicators."""

    live = sum(table["live_tuples"] for table in tables)
    dead = sum(table["dead_tuples"] for table in tables)

    return {
        "total_tables": len(tables),
        "healthy_tables": sum(table["maintenance"]["status"] == "healthy" for table in tables),
        "warning_tables": sum(table["maintenance"]["status"] == "warning" for table in tables),
        "review_tables": sum(table["maintenance"]["status"] == "review" for table in tables),
        "total_live_tuples": live,
        "total_dead_tuples": dead,
        "overall_dead_tuple_percentage": calculate_ratio(
            dead,
            live + dead,
        ),
        "total_findings": sum(table["maintenance"]["finding_count"] for table in tables),
    }
