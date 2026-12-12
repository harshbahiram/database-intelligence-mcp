from database_mcp.analyzers.quality_scoring import (
    calculate_quality_score,
    validate_weights,
)
from database_mcp.config import Settings
from database_mcp.contracts import DatabasePool, Row
from database_mcp.database.data_quality import (
    calculate_percentage,
    detect_duplicates,
    detect_null_values,
    detect_orphan_records,
)
from database_mcp.database.schema import get_relationships


def score_table_quality(
    pool: DatabasePool,
    settings: Settings,
    table: str,
    schema: str = "public",
    columns: list[str] | None = None,
    unique_columns: list[str] | None = None,
    include_integrity: bool = True,
    weights: dict[str, float] | None = None,
    *,
    relationships: list[dict] | None = None,
) -> Row:
    """Evaluate completeness, uniqueness and referential integrity."""

    weights = validate_weights(weights)

    completeness = detect_null_values(
        pool=pool,
        table=table,
        schema=schema,
        columns=columns,
    )

    total_rows = completeness["total_rows"]

    dimensions = {
        "completeness": completeness["overall_completeness"],
        "uniqueness": None,
        "referential_integrity": None,
    }

    duplicate_summary = None

    if unique_columns is not None:
        duplicates = detect_duplicates(
            pool=pool,
            settings=settings,
            table=table,
            schema=schema,
            columns=unique_columns,
            include_samples=False,
        )

        excess = duplicates["excess_duplicate_rows"]

        if total_rows > 0 and excess <= total_rows:
            dimensions["uniqueness"] = calculate_percentage(
                total_rows - excess,
                total_rows,
            )

        duplicate_summary = {
            "columns": unique_columns,
            "duplicate_groups": duplicates["duplicate_groups"],
            "affected_rows": duplicates["affected_rows"],
            "excess_duplicate_rows": excess,
        }

    relationship_results = []
    checked_references = 0
    orphan_references = 0

    if include_integrity:
        if relationships is None:
            relationships = get_relationships(pool, schema)

        for relationship in relationships:
            if relationship["source_table"] != table:
                continue

            result = detect_orphan_records(
                pool=pool,
                settings=settings,
                source_schema=relationship["source_schema"],
                source_table=relationship["source_table"],
                source_columns=relationship["source_columns"],
                target_schema=relationship["target_schema"],
                target_table=relationship["target_table"],
                target_columns=relationship["target_columns"],
                match_type=relationship.get("match_type", "simple"),
                include_samples=False,
            )

            checked_references += result["checked_rows"]
            orphan_references += result["orphan_rows"]

            relationship_results.append(
                {
                    "constraint": relationship["constraint_name"],
                    "target_schema": result["target_schema"],
                    "target_table": result["target_table"],
                    "checked_rows": result["checked_rows"],
                    "orphan_rows": result["orphan_rows"],
                }
            )

        dimensions["referential_integrity"] = calculate_percentage(
            checked_references - orphan_references,
            checked_references,
        )

    scoring = calculate_quality_score(
        dimensions,
        weights,
    )

    return {
        "schema": schema,
        "table": table,
        "total_rows": total_rows,
        **scoring,
        "metrics": {
            "completeness": {
                "total_columns": completeness["total_columns"],
                "total_cells": completeness["total_cells"],
                "missing_cells": completeness["missing_cells"],
                "incomplete_rows": completeness["incomplete_rows"],
            },
            "uniqueness": duplicate_summary,
            "referential_integrity": {
                "evaluated": include_integrity,
                "relationships_checked": len(relationship_results),
                "checked_references": checked_references,
                "orphan_references": orphan_references,
                "relationships": relationship_results,
            },
        },
        "note": (
            "Scores reflect selected columns, declared relationships "
            "and data visible to the connected database role. "
            "Dimensions may use separate database snapshots."
        ),
    }
