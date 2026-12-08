from datetime import UTC, datetime

from psycopg_pool import ConnectionPool

from database_mcp.database.performance import analyze_indexes
from database_mcp.database.schema import (
    describe_table,
    get_relationships,
    get_table_statistics,
)
from database_mcp.database.schema_overview import validate_schema_name

MAX_TABLE_ITEMS = 100


def validate_table_access(
    pool: ConnectionPool,
    schema: str,
    table: str,
) -> None:
    """Verify that a supported table is accessible."""

    validate_schema_name(schema)

    if not table or not table.strip():
        raise ValueError("Table name cannot be empty.")

    query = """
        SELECT c.oid

        FROM pg_catalog.pg_class c

        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace

        WHERE n.nspname = %s
          AND c.relname = %s
          AND c.relkind = 'r'
          AND c.relpersistence IN ('p', 'u')
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_table_privilege(c.oid, 'SELECT')
    """

    with pool.connection() as conn:
        result = conn.execute(
            query,
            (schema, table),
        ).fetchone()

    if result is None:
        raise ValueError(
            "Table not found, unsupported or inaccessible."
        )


def get_table_overview(
    pool: ConnectionPool,
    table: str,
    schema: str = "public",
    limit: int = MAX_TABLE_ITEMS,
) -> dict:
    """Retrieve comprehensive metadata for an accessible table."""

    if not 1 <= limit <= MAX_TABLE_ITEMS:
        raise ValueError(
            f"limit must be between 1 and {MAX_TABLE_ITEMS}."
        )

    validate_table_access(pool, schema, table)

    metadata = describe_table(
        pool,
        table=table,
        schema=schema,
    )

    statistics = get_table_statistics(
        pool,
        table=table,
        schema=schema,
    )

    indexes = analyze_indexes(
        pool,
        schema=schema,
        table=table,
    )

    relationships = get_relationships(
        pool,
        schema=schema,
    )

    outgoing = [
        item
        for item in relationships
        if item["source_schema"] == schema
        and item["source_table"] == table
    ]

    incoming = [
        item
        for item in relationships
        if item["target_schema"] == schema
        and item["target_table"] == table
    ]

    columns = metadata["columns"]
    constraints = metadata["constraints"]

    return {
        "schema": schema,
        "table": table,
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": {
            "column_count": len(columns),
            "constraint_count": len(constraints),
            "index_count": len(indexes),
            "outgoing_relationships": len(outgoing),
            "incoming_relationships": len(incoming),
        },
        "columns": columns[:limit],
        "constraints": constraints[:limit],
        "indexes": indexes[:limit],
        "relationships": {
            "outgoing": outgoing[:limit],
            "incoming": incoming[:limit],
        },
        "statistics": statistics,
        "limit": limit,
        "truncated": {
            "columns": len(columns) > limit,
            "constraints": len(constraints) > limit,
            "indexes": len(indexes) > limit,
            "outgoing_relationships": len(outgoing) > limit,
            "incoming_relationships": len(incoming) > limit,
        },
        "note": (
            "Metadata is collected through separate database "
            "observations. Incoming relationships are limited "
            "to foreign keys originating in the selected schema. "
            "Row counts are estimates. No table records are returned."
        ),
    }