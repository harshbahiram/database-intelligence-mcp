from database_mcp.contracts import Row


def covers_foreign_key(
    index: dict,
    columns: list[str],
) -> bool:
    """Check whether an index covers foreign key columns."""

    if not columns:
        return False

    if (
        not index["is_valid"]
        or not index["is_ready"]
        or index["is_partial"]
        or index["is_expression"]
        or index["index_type"] != "btree"
    ):
        return False

    key_columns = index["key_column_names"]

    if len(key_columns) < len(columns):
        return False

    leading_columns = key_columns[: len(columns)]

    return set(leading_columns) == set(columns)


def find_missing_foreign_key_indexes(
    relationships: list[dict],
    indexes: list[dict],
) -> list[Row]:
    """Identify foreign keys without suitable supporting indexes."""

    indexes_by_table: dict[tuple[str, str], list[dict]] = {}

    for index in indexes:
        key = (index["schema"], index["table"])
        indexes_by_table.setdefault(key, []).append(index)

    findings = []

    for relationship in relationships:
        key = (
            relationship["source_schema"],
            relationship["source_table"],
        )

        columns = relationship["source_columns"]
        table_indexes = indexes_by_table.get(key, [])

        if any(covers_foreign_key(index, columns) for index in table_indexes):
            continue

        findings.append(
            {
                "type": "missing_foreign_key_index",
                "schema": relationship["source_schema"],
                "table": relationship["source_table"],
                "constraint": relationship["constraint_name"],
                "columns": columns,
                "referenced_schema": relationship["target_schema"],
                "referenced_table": relationship["target_table"],
                "severity": "info",
                "message": ("No suitable supporting B-tree index was found for this foreign key."),
            }
        )

    return findings
