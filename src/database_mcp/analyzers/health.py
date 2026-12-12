from database_mcp.contracts import Row


def calculate_ratio(
    numerator: int,
    denominator: int,
) -> float | None:
    """Calculate a percentage when observations exist."""

    if denominator == 0:
        return None

    return round(numerator / denominator * 100, 2)


def analyze_database_health(metrics: dict) -> Row:
    """Evaluate database operational health indicators."""

    findings = []

    connection_usage = calculate_ratio(
        metrics["server_connections"],
        metrics["max_connections"],
    )

    cache_hit_ratio = calculate_ratio(
        metrics["blocks_hit"],
        metrics["blocks_hit"] + metrics["blocks_read"],
    )

    rollback_ratio = calculate_ratio(
        metrics["transactions_rolled_back"],
        metrics["transactions_committed"] + metrics["transactions_rolled_back"],
    )

    if connection_usage is not None:
        if connection_usage >= 90:
            findings.append(
                {
                    "type": "connection_saturation",
                    "severity": "critical",
                    "message": "Connection utilization is at least 90%.",
                    "recommendation": (
                        "Review connection pooling and investigate "
                        "long-lived or unnecessary connections."
                    ),
                }
            )

        elif connection_usage >= 75:
            findings.append(
                {
                    "type": "high_connection_usage",
                    "severity": "warning",
                    "message": "Connection utilization is at least 75%.",
                    "recommendation": ("Monitor connection growth and pool utilization."),
                }
            )

    total_blocks = metrics["blocks_hit"] + metrics["blocks_read"]

    if total_blocks >= 1000 and cache_hit_ratio is not None and cache_hit_ratio < 90:
        findings.append(
            {
                "type": "low_cache_hit_ratio",
                "severity": "warning",
                "message": "Database cache hit ratio is below 90%.",
                "recommendation": (
                    "Review workload characteristics, query plans "
                    "and database memory configuration."
                ),
            }
        )

    total_transactions = metrics["transactions_committed"] + metrics["transactions_rolled_back"]

    if total_transactions >= 100 and rollback_ratio is not None and rollback_ratio >= 10:
        findings.append(
            {
                "type": "high_rollback_ratio",
                "severity": "warning",
                "message": "Transaction rollback ratio is at least 10%.",
                "recommendation": (
                    "Investigate application errors and transaction failure patterns."
                ),
            }
        )

    if metrics["deadlocks"] > 0:
        findings.append(
            {
                "type": "deadlocks_detected",
                "severity": "warning",
                "message": "Deadlocks have been recorded.",
                "recommendation": (
                    "Review transaction ordering, lock acquisition and transaction duration."
                ),
            }
        )

    if any(finding["severity"] == "critical" for finding in findings):
        status = "critical"

    elif findings:
        status = "warning"

    else:
        status = "healthy"

    return {
        "status": status,
        "connection_usage_percentage": connection_usage,
        "cache_hit_ratio": cache_hit_ratio,
        "rollback_ratio": rollback_ratio,
        "finding_count": len(findings),
        "findings": findings,
    }
