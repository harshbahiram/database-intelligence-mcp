def format_bytes(size: int) -> str:
    """Convert bytes into a human-readable binary size."""

    if size < 0:
        raise ValueError("Storage size cannot be negative.")

    value = float(size)

    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if value < 1024 or unit == "PiB":
            return f"{value:.2f} {unit}"

        value /= 1024

    raise RuntimeError("Unable to format storage size.")


def storage_percentage(
    size: int,
    total: int,
) -> float | None:
    """Calculate storage utilization percentage."""

    if total == 0:
        return None

    return round(size / total * 100, 2)


def summarize_storage(tables: list[dict]) -> dict:
    """Aggregate physical table and index storage."""

    table_bytes = sum(
        table["table_size_bytes"]
        for table in tables
    )

    index_bytes = sum(
        table["index_size_bytes"]
        for table in tables
    )

    toast_bytes = sum(
        table["toast_size_bytes"]
        for table in tables
    )

    total_bytes = sum(
        table["total_size_bytes"]
        for table in tables
    )

    return {
        "table_count": len(tables),
        "table_size_bytes": table_bytes,
        "index_size_bytes": index_bytes,
        "toast_size_bytes": toast_bytes,
        "total_size_bytes": total_bytes,
        "table_size": format_bytes(table_bytes),
        "index_size": format_bytes(index_bytes),
        "toast_size": format_bytes(toast_bytes),
        "total_size": format_bytes(total_bytes),
        "index_percentage": storage_percentage(
            index_bytes,
            total_bytes,
        ),
    }


def summarize_schema_storage(
    tables: list[dict],
) -> list[dict]:
    """Group physical storage by schema."""

    grouped = {}

    for table in tables:
        grouped.setdefault(
            table["schema"],
            [],
        ).append(table)

    summaries = [
        {
            "schema": schema,
            **summarize_storage(schema_tables),
        }
        for schema, schema_tables in grouped.items()
    ]

    return sorted(
        summaries,
        key=lambda item: (
            -item["total_size_bytes"],
            item["schema"],
        ),
    )


def analyze_storage(tables: list[dict]) -> list[dict]:
    """Identify storage patterns requiring investigation."""

    findings = []

    total_bytes = sum(
        table["total_size_bytes"]
        for table in tables
    )

    for table in tables:
        table_bytes = table["table_size_bytes"]
        index_bytes = table["index_size_bytes"]
        toast_bytes = table["toast_size_bytes"]

        table_share = storage_percentage(
            table["total_size_bytes"],
            total_bytes,
        )

        identity = {
            "schema": table["schema"],
            "table": table["table"],
        }

        if (
            index_bytes >= 1024**2
            and index_bytes > table_bytes
        ):
            findings.append({
                **identity,
                "type": "high_index_storage",
                "severity": "info",
                "message": (
                    "Index storage exceeds table storage."
                ),
                "recommendation": (
                    "Review index usage, redundant indexes "
                    "and workload requirements."
                ),
            })

        if (
            table_share is not None
            and table_share >= 50
            and table["total_size_bytes"] >= 1024**2
        ):
            findings.append({
                **identity,
                "type": "storage_concentration",
                "severity": "info",
                "percentage": table_share,
                "message": (
                    "This table occupies at least half "
                    "of the analyzed storage."
                ),
                "recommendation": (
                    "Review data retention, growth patterns "
                    "and partitioning requirements."
                ),
            })

        if (
            toast_bytes >= 1024**2
            and toast_bytes > table_bytes / 2
        ):
            findings.append({
                **identity,
                "type": "high_toast_storage",
                "severity": "info",
                "message": (
                    "TOAST accounts for more than half "
                    "of the table storage."
                ),
                "recommendation": (
                    "Review large text, JSON and binary "
                    "attributes and retention requirements."
                ),
            })

    return findings