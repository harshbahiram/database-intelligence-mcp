from database_mcp.contracts import Row


def classify_index_usage(index: dict) -> str:
    """Classify an index using its properties and usage statistics."""

    if not index["is_valid"] or not index["is_ready"]:
        return "invalid"

    if index["is_primary"] or index["is_unique"] or index["supports_constraint"]:
        return "protected"

    if index["index_scans"] is None:
        return "unknown"

    if index["index_scans"] == 0:
        return "potentially_unused"

    return "used"


def summarize_index_usage(indexes: list[dict]) -> Row:
    """Summarize index usage and storage consumption."""

    summary = {
        "total_indexes": len(indexes),
        "used_indexes": 0,
        "potentially_unused_indexes": 0,
        "protected_indexes": 0,
        "invalid_indexes": 0,
        "unknown_indexes": 0,
        "total_size_bytes": 0,
        "potentially_unused_size_bytes": 0,
    }

    for index in indexes:
        status = classify_index_usage(index)

        summary[f"{status}_indexes"] += 1
        summary["total_size_bytes"] += index["size_bytes"]

        if status == "potentially_unused":
            summary["potentially_unused_size_bytes"] += index["size_bytes"]

    return summary
