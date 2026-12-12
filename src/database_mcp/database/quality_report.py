import logging
from datetime import UTC, datetime

from psycopg import Error
from psycopg_pool import PoolTimeout

from database_mcp.analyzers.quality_findings import (
    SEVERITY_ORDER,
    generate_quality_findings,
    summarize_findings,
)
from database_mcp.analyzers.quality_scoring import (
    classify_quality,
    validate_weights,
)
from database_mcp.config import Settings
from database_mcp.contracts import DatabasePool, Row
from database_mcp.database.quality_score import score_table_quality
from database_mcp.database.schema import get_relationships, list_tables
from database_mcp.database.schema_overview import audit_scope_has_tables

logger = logging.getLogger(__name__)

MAX_AUDIT_TABLES = 50


def generate_data_quality_report(
    pool: DatabasePool,
    settings: Settings,
    schema: str = "public",
    table: str | None = None,
    unique_columns_by_table: dict[str, list[str]] | None = None,
    include_integrity: bool = True,
    weights: dict[str, float] | None = None,
    max_tables: int = 10,
    *,
    relationships: list[dict] | None = None,
) -> Row:
    """Generate a bounded, read-only data quality audit."""

    if not 1 <= max_tables <= MAX_AUDIT_TABLES:
        raise ValueError(f"max_tables must be between 1 and {MAX_AUDIT_TABLES}.")

    weights = validate_weights(weights)
    unique_columns_by_table = unique_columns_by_table or {}

    has_tables = audit_scope_has_tables(pool, schema)
    available_tables = sorted(
        item["table_name"]
        for item in (list_tables(pool, schema) if has_tables else ())
        if item["table_type"] == "BASE TABLE"
    )

    if table is not None:
        if table not in available_tables:
            raise ValueError(f"Table '{schema}.{table}' not found or inaccessible.")

        candidates = [table]
    else:
        candidates = available_tables

    unknown_tables = unique_columns_by_table.keys() - set(candidates)

    if unknown_tables:
        raise ValueError(f"Unknown audit tables: {sorted(unknown_tables)}")

    selected_tables = candidates[:max_tables]

    reports = []
    findings = []
    errors = []

    for table_name in selected_tables:
        try:
            if include_integrity and relationships is None:
                relationships = get_relationships(pool, schema)
            report = score_table_quality(
                relationships=relationships,
                pool=pool,
                settings=settings,
                schema=schema,
                table=table_name,
                unique_columns=unique_columns_by_table.get(table_name),
                include_integrity=include_integrity,
                weights=weights,
            )

            table_findings = generate_quality_findings(report)

            reports.append(
                {
                    **report,
                    "findings": table_findings,
                    "finding_summary": summarize_findings(table_findings),
                }
            )

            findings.extend(table_findings)

        except (Error, PoolTimeout, ValueError) as exc:
            logger.warning(
                "Quality audit failed for %s.%s (%s)",
                schema,
                table_name,
                type(exc).__name__,
            )

            errors.append(
                {
                    "table": table_name,
                    "error_type": type(exc).__name__,
                    "message": (
                        "Table audit could not be completed. "
                        "Review permissions, column mappings "
                        "and database availability."
                    ),
                }
            )

    scores = [report["overall_score"] for report in reports if report["overall_score"] is not None]

    overall_score = round(sum(scores) / len(scores), 2) if scores else None

    findings.sort(key=lambda item: SEVERITY_ORDER[item["severity"]])

    if not candidates:
        status = "no_tables"
    elif not reports:
        status = "failed"
    elif errors or len(selected_tables) < len(candidates):
        status = "partial"
    else:
        status = "completed"

    return {
        "report_type": "data_quality_audit",
        "generated_at": datetime.now(UTC).isoformat(),
        "schema": schema,
        "scope": "table" if table is not None else "schema",
        "status": status,
        "summary": {
            "total_tables": len(candidates),
            "attempted_tables": len(selected_tables),
            "audited_tables": len(reports),
            "failed_tables": len(errors),
            "skipped_tables": len(candidates) - len(selected_tables),
            "scored_tables": len(scores),
            "total_rows_audited": sum(report["total_rows"] for report in reports),
            "overall_score": overall_score,
            **classify_quality(overall_score),
            "average_weight_coverage": (
                round(
                    sum(report["weight_coverage_percentage"] for report in reports) / len(reports),
                    2,
                )
                if reports
                else None
            ),
        },
        "finding_summary": summarize_findings(findings),
        "findings": findings,
        "tables": reports,
        "errors": errors,
        "skipped_tables": candidates[max_tables:],
        "note": (
            "The overall score is an equally weighted average "
            "of evaluated table scores. Results reflect accessible "
            "data and configured dimensions. Audits may use "
            "separate database snapshots. Recommendations are "
            "advisory; no records have been modified."
        ),
    }
