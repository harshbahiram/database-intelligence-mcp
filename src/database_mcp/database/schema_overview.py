from datetime import UTC, datetime

from database_mcp.contracts import DatabasePool, Row
from database_mcp.database.schema import relationship_page
from database_mcp.security.errors import AuditScopeUnavailable
from database_mcp.security.schema import validate_schema_name

MAX_SCHEMA_OBJECTS = 100


def audit_scope_has_tables(pool: DatabasePool, schema: str) -> bool:
    """Check schema USAGE and visible relations in one catalog observation."""
    validate_schema_name(schema)
    query = """
        SELECT EXISTS (
            SELECT 1 FROM information_schema.tables AS t WHERE t.table_schema = n.nspname
        ) AS has_tables
        FROM pg_catalog.pg_namespace AS n
        WHERE n.nspname = %s AND has_schema_privilege(n.oid, 'USAGE')
    """
    with pool.connection() as conn:
        row = conn.execute(query, (schema,)).fetchone()
    if row is None:
        raise AuditScopeUnavailable()
    return row["has_tables"]


def discover_schemas(pool: DatabasePool) -> list[Row]:
    """Discover accessible non-system schemas."""

    query = """
        SELECT
            n.nspname AS schema

        FROM pg_catalog.pg_namespace n

        WHERE n.nspname <> 'information_schema'
          AND LEFT(n.nspname, 3) <> 'pg_'
          AND has_schema_privilege(n.oid, 'USAGE')

        ORDER BY n.nspname
    """

    with pool.connection() as conn:
        return conn.execute(query).fetchall()


def get_schema_overview(
    pool: DatabasePool,
    schema: str,
    limit: int = MAX_SCHEMA_OBJECTS,
) -> Row:
    """Retrieve accessible objects and relationships for a schema."""

    validate_schema_name(schema)

    if not 1 <= limit <= MAX_SCHEMA_OBJECTS:
        raise ValueError(f"limit must be between 1 and {MAX_SCHEMA_OBJECTS}.")

    schema_query = """
        SELECT n.oid AS schema_oid

        FROM pg_catalog.pg_namespace n

        WHERE n.nspname = %s
          AND has_schema_privilege(n.oid, 'USAGE')
    """

    objects_query = """
        WITH objects AS (SELECT
            c.relname AS name,

            CASE c.relkind
                WHEN 'r' THEN 'table'
                WHEN 'p' THEN 'partitioned_table'
                WHEN 'v' THEN 'view'
                WHEN 'm' THEN 'materialized_view'
                WHEN 'f' THEN 'foreign_table'
            END AS object_type,

            (
                SELECT COUNT(*)

                FROM pg_catalog.pg_attribute a

                WHERE a.attrelid = c.oid
                  AND a.attnum > 0
                  AND NOT a.attisdropped
            ) AS column_count

        FROM pg_catalog.pg_class c

        WHERE c.relnamespace = %s
          AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
          AND c.relpersistence IN ('p', 'u')
          AND has_table_privilege(c.oid, 'SELECT')

        )
        SELECT name, object_type, column_count,
               count(*) OVER () AS total_objects,
               count(*) FILTER (WHERE object_type IN ('table','partitioned_table'))
                   OVER () AS tables,
               count(*) FILTER (WHERE object_type = 'view') OVER () AS views,
               count(*) FILTER (WHERE object_type = 'materialized_view')
                   OVER () AS materialized_views,
               count(*) FILTER (WHERE object_type = 'foreign_table') OVER () AS foreign_tables,
               sum(column_count) OVER () AS total_columns
        FROM objects ORDER BY name LIMIT %s
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")

            metadata = conn.execute(
                schema_query,
                (schema,),
            ).fetchone()

            if metadata is None:
                raise ValueError(f"Schema '{schema}' not found or inaccessible.")

            objects = conn.execute(
                objects_query,
                (metadata["schema_oid"], limit),
            ).fetchall()

    relationships, relationship_count = relationship_page(pool, schema, limit)
    summary = {
        key: int(objects[0][key]) if objects else 0
        for key in (
            "total_objects",
            "tables",
            "views",
            "materialized_views",
            "foreign_tables",
            "total_columns",
        )
    }
    summary["foreign_keys"] = relationship_count
    for item in objects:
        for key in summary:
            item.pop(key, None)

    return {
        "schema": schema,
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": summary,
        "objects": objects,
        "relationships": relationships,
        "returned_objects": min(len(objects), limit),
        "returned_relationships": min(
            len(relationships),
            limit,
        ),
        "limit": limit,
        "objects_truncated": summary["total_objects"] > limit,
        "relationships_truncated": (relationship_count > limit),
        "note": (
            "Only objects with table-level SELECT permission "
            "are included. Relationships are collected "
            "separately and may reference other schemas."
        ),
    }
