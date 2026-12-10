from datetime import UTC, datetime

from psycopg_pool import ConnectionPool

from database_mcp.database.schema import get_relationships
from database_mcp.security.errors import AuditScopeUnavailable

MAX_SCHEMA_OBJECTS = 100


def validate_schema_name(schema: str) -> None:
    """Reject empty names and PostgreSQL system schemas."""

    if not schema or not schema.strip():
        raise ValueError("Schema name cannot be empty.")

    if schema.lower() == "information_schema" or schema.lower().startswith("pg_"):
        raise ValueError("System schemas are not allowed.")


def audit_scope_has_tables(pool: ConnectionPool, schema: str) -> bool:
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


def discover_schemas(pool: ConnectionPool) -> list[dict]:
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
    pool: ConnectionPool,
    schema: str,
    limit: int = MAX_SCHEMA_OBJECTS,
) -> dict:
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
        SELECT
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

        ORDER BY c.relname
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
                (metadata["schema_oid"],),
            ).fetchall()

    relationships = get_relationships(pool, schema)

    summary = {
        "total_objects": len(objects),
        "tables": sum(
            item["object_type"]
            in {
                "table",
                "partitioned_table",
            }
            for item in objects
        ),
        "views": sum(item["object_type"] == "view" for item in objects),
        "materialized_views": sum(item["object_type"] == "materialized_view" for item in objects),
        "foreign_tables": sum(item["object_type"] == "foreign_table" for item in objects),
        "total_columns": sum(item["column_count"] for item in objects),
        "foreign_keys": len(relationships),
    }

    return {
        "schema": schema,
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": summary,
        "objects": objects[:limit],
        "relationships": relationships[:limit],
        "returned_objects": min(len(objects), limit),
        "returned_relationships": min(
            len(relationships),
            limit,
        ),
        "limit": limit,
        "objects_truncated": len(objects) > limit,
        "relationships_truncated": (len(relationships) > limit),
        "note": (
            "Only objects with table-level SELECT permission "
            "are included. Relationships are collected "
            "separately and may reference other schemas."
        ),
    }
