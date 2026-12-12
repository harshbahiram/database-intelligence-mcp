import logging
from datetime import UTC, datetime
from functools import cache, partial
from time import perf_counter

from psycopg import Error
from psycopg_pool import PoolTimeout

from database_mcp.analyzers.audit import summarize_audit
from database_mcp.config import Settings
from database_mcp.contracts import AuditResult, DatabasePool, Row
from database_mcp.database.columns import validate_columns
from database_mcp.database.connections import get_active_connections
from database_mcp.database.diagram import generate_er_diagram
from database_mcp.database.health import get_database_health
from database_mcp.database.locks import get_database_locks
from database_mcp.database.maintenance import analyze_table_maintenance
from database_mcp.database.performance import recommend_indexes
from database_mcp.database.quality_report import (
    generate_data_quality_report,
)
from database_mcp.database.query import resolve_limit
from database_mcp.database.schema import get_relationships, list_tables
from database_mcp.database.schema_overview import audit_scope_has_tables
from database_mcp.database.storage import get_database_size

logger = logging.getLogger(__name__)

DEFAULT_SECTIONS = (
    "schema",
    "performance",
    "health",
    "storage",
    "connections",
    "maintenance",
    "locks",
    "diagram",
)

AVAILABLE_SECTIONS = (
    *DEFAULT_SECTIONS,
    "data_quality",
)


def validate_sections(
    sections: list[str] | None,
) -> list[str]:
    """Validate requested audit sections."""

    if sections is None:
        return list(DEFAULT_SECTIONS)

    if not sections:
        raise ValueError("At least one audit section is required.")

    if len(sections) != len(set(sections)):
        raise ValueError("Duplicate audit sections are not allowed.")

    unknown = set(sections) - set(AVAILABLE_SECTIONS)

    if unknown:
        raise ValueError("Unknown audit sections: " + ", ".join(sorted(unknown)))

    return sections


def collect_schema(
    pool: DatabasePool,
    schema: str,
    limit: int,
    relationships: list[dict] | None = None,
) -> Row:
    """Collect bounded schema metadata."""

    tables = list_tables(pool, schema)
    if relationships is None:
        relationships = get_relationships(pool, schema)

    return {
        "schema": schema,
        "table_count": len(tables),
        "relationship_count": len(relationships),
        "tables": tables[:limit],
        "relationships": relationships[:limit],
        "tables_truncated": len(tables) > limit,
        "relationships_truncated": (len(relationships) > limit),
    }


def generate_audit_report(
    pool: DatabasePool,
    settings: Settings,
    schema: str = "public",
    sections: list[str] | None = None,
    unique_columns_by_table: dict[str, list[str]] | None = None,
    max_tables: int = 10,
    limit: int | None = None,
) -> AuditResult:
    """Generate a comprehensive read-only database audit."""

    selected = validate_sections(sections)
    limit = resolve_limit(settings, limit)

    if not 1 <= max_tables <= 50:
        raise ValueError("max_tables must be between 1 and 50.")

    if unique_columns_by_table is not None and "data_quality" not in selected:
        raise ValueError("Uniqueness configuration requires the data_quality section.")

    started = perf_counter()
    has_tables = audit_scope_has_tables(pool, schema)
    generated_at = datetime.now(UTC).isoformat()

    relationships = cache(partial(get_relationships, pool, schema))
    if unique_columns_by_table:
        available = {
            item["table_name"]
            for item in list_tables(pool, schema)
            if item["table_type"] == "BASE TABLE"
        }
        if unique_columns_by_table.keys() - available:
            raise ValueError("Unknown audit tables in uniqueness configuration.")
        with pool.connection() as conn:
            for table, columns in unique_columns_by_table.items():
                validate_columns(conn, schema, table, columns)

    handlers = {
        "schema": lambda: collect_schema(
            pool,
            schema,
            limit,
            relationships=relationships(),
        ),
        "performance": lambda: recommend_indexes(
            pool,
            relationships=relationships(),
            schema=schema,
        ),
        "health": lambda: get_database_health(pool),
        "storage": lambda: get_database_size(
            pool,
            settings,
            schema=schema,
            limit=limit,
        ),
        "connections": lambda: get_active_connections(
            pool,
            settings,
            limit=limit,
        ),
        "maintenance": lambda: analyze_table_maintenance(
            pool,
            settings,
            schema=schema,
            limit=limit,
        ),
        "locks": lambda: get_database_locks(
            pool,
            settings,
            limit=limit,
        ),
        "diagram": lambda: generate_er_diagram(
            pool,
            relationships=relationships(),
            schema=schema,
            include_columns=False,
            max_tables=max_tables,
        ),
        "data_quality": lambda: generate_data_quality_report(
            pool,
            settings,
            relationships=relationships(),
            schema=schema,
            unique_columns_by_table=unique_columns_by_table,
            max_tables=max_tables,
        ),
    }

    results = {}
    errors = []

    for name in selected:
        if not has_tables and name not in {"health", "connections", "locks"}:
            results[name] = {"status": "not_evaluated", "duration_ms": 0, "result": None}
            continue
        section_started = perf_counter()

        try:
            result = handlers[name]()
            status = "completed"

            if name == "data_quality":
                status = result["status"]
                if status == "no_tables":
                    status = "not_evaluated"
                elif status == "failed":
                    errors.append(
                        {
                            "section": name,
                            "error_type": "AssessmentFailed",
                            "message": "No table quality assessment succeeded.",
                        }
                    )

            if name == "performance":
                recommendations = result["recommendations"]

                result = {
                    **result,
                    "recommendations": recommendations[:limit],
                    "truncated": len(recommendations) > limit,
                }

            results[name] = {
                "status": status,
                "duration_ms": round(
                    (perf_counter() - section_started) * 1000,
                    2,
                ),
                "result": result,
            }

        except (Error, PoolTimeout, ValueError, RuntimeError) as exc:
            logger.warning(
                "Audit section %s failed: %s",
                name,
                type(exc).__name__,
            )

            error = {
                "section": name,
                "error_type": type(exc).__name__,
                "message": "Audit section could not be completed.",
            }

            errors.append(error)

            results[name] = {
                "status": "failed",
                "duration_ms": round(
                    (perf_counter() - section_started) * 1000,
                    2,
                ),
                "result": None,
            }

    summary = summarize_audit(results, errors)

    return {
        "report_type": "database_intelligence_audit",
        "generated_at": generated_at,
        "database": settings.db_name,
        "schema": schema,
        "scope_status": "accessible" if has_tables else "empty",
        "status": summary["status"],
        "duration_ms": round(
            (perf_counter() - started) * 1000,
            2,
        ),
        "summary": summary,
        "requested_sections": selected,
        "available_sections": list(AVAILABLE_SECTIONS),
        "max_tables": max_tables,
        "limit": limit,
        "sections": results,
        "errors": errors,
        "note": (
            "Audit sections use separate database observations. "
            "Health, connections and locks cover database-level "
            "activity. Other sections are schema-scoped. "
            "Findings may overlap across sections. "
            "Data quality scans require explicit selection. "
            "No database modifications have been performed."
        ),
    }
