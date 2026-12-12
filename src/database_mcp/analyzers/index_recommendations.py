from psycopg import sql

from database_mcp.contracts import Row


def generate_create_index_sql(
    schema: str,
    table: str,
    columns: list[str],
) -> str:
    """Generate safely quoted index creation SQL."""

    if not columns:
        raise ValueError("At least one index column is required.")

    return (
        sql.SQL("CREATE INDEX ON {}.{} ({});")
        .format(
            sql.Identifier(schema),
            sql.Identifier(table),
            sql.SQL(", ").join(sql.Identifier(column) for column in columns),
        )
        .as_string()
    )


def recommend_missing_indexes(
    findings: list[dict],
) -> list[Row]:
    """Generate deduplicated foreign key index recommendations."""

    recommendations = []
    seen = set()

    for finding in findings:
        schema = finding["schema"]
        table = finding["table"]
        columns = finding["columns"]

        key = (
            schema,
            table,
            frozenset(columns),
        )

        if key in seen:
            continue

        seen.add(key)

        recommendations.append(
            {
                "type": "create_index",
                "reason": "missing_foreign_key_index",
                "schema": schema,
                "table": table,
                "columns": columns,
                "priority": "review",
                "sql": generate_create_index_sql(
                    schema,
                    table,
                    columns,
                ),
                "message": (
                    "Consider adding a supporting index for "
                    "foreign key lookups and integrity checks."
                ),
            }
        )

    return recommendations


def is_redundancy_candidate(index: dict) -> bool:
    """Check whether an index is eligible for redundancy analysis."""

    return (
        index["index_type"] == "btree"
        and index["is_valid"]
        and index["is_ready"]
        and not index["is_partial"]
        and not index["is_expression"]
        and bool(index["key_columns"])
        and not index["included_columns"]
    )


def find_redundant_indexes(
    indexes: list[dict],
) -> list[Row]:
    """Identify potentially overlapping B-tree indexes."""

    candidates = [index for index in indexes if is_redundancy_candidate(index)]

    findings = []

    by_table: dict[tuple[str, str], list[dict]] = {}
    for index in candidates:
        by_table.setdefault((index["schema"], index["table"]), []).append(index)

    for index in candidates:
        if index["is_primary"] or index["is_unique"] or index["supports_constraint"]:
            continue

        keys = index["key_columns"]

        for other in by_table[index["schema"], index["table"]]:
            if index["index_name"] == other["index_name"]:
                continue

            other_keys = other["key_columns"]

            if len(other_keys) <= len(keys):
                continue

            if other_keys[: len(keys)] != keys:
                continue

            findings.append(
                {
                    "type": "potentially_redundant_index",
                    "schema": index["schema"],
                    "table": index["table"],
                    "index": index["index_name"],
                    "covering_index": other["index_name"],
                    "columns": keys,
                    "size_bytes": index["size_bytes"],
                    "priority": "review",
                    "message": (
                        "A wider index has matching leading keys. "
                        "Review workload, index properties and "
                        "storage before considering removal."
                    ),
                }
            )

            break

    return findings


def recommend_unused_indexes(
    indexes: list[dict],
) -> list[Row]:
    """Generate review recommendations for indexes with zero scans."""

    return [
        {
            "type": "review_unused_index",
            "schema": index["schema"],
            "table": index["table"],
            "index": index["index_name"],
            "size_bytes": index["size_bytes"],
            "priority": "review",
            "message": (
                "No index scans have been recorded. Review workload history before removal."
            ),
        }
        for index in indexes
        if index["usage_status"] == "potentially_unused"
    ]
