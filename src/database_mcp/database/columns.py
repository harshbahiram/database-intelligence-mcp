from database_mcp.contracts import Row
from database_mcp.security.schema import validate_schema_name


def accessible_columns(conn, schema: str, table: str) -> list[Row]:
    validate_schema_name(schema)
    metadata_query = """
        SELECT
            a.attname AS column_name,
            NOT a.attnotnull AS is_nullable,
            CASE WHEN tn.nspname = 'pg_catalog' THEN t.typname::text
                 ELSE tn.nspname || '.' || t.typname END AS type_name
        FROM pg_catalog.pg_attribute a
        JOIN pg_catalog.pg_class c
            ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace
        JOIN pg_catalog.pg_type t ON t.oid = a.atttypid
        JOIN pg_catalog.pg_namespace tn ON tn.oid = t.typnamespace
        WHERE n.nspname = %s
          AND c.relname = %s
          AND c.relkind IN ('r', 'p')
          AND a.attnum > 0
          AND NOT a.attisdropped
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_column_privilege(c.oid, a.attnum, 'SELECT')
        ORDER BY a.attnum
    """

    rows = conn.execute(metadata_query, (schema, table)).fetchall()
    if not rows:
        raise ValueError(f"Table '{schema}.{table}' not found or inaccessible.")
    return rows


def select_columns(metadata, columns: list[str]) -> None:
    if not columns:
        raise ValueError("At least one column is required.")
    if len(columns) != len(set(columns)):
        raise ValueError("Column names must be unique.")
    if not set(columns).issubset(row["column_name"] for row in metadata):
        raise ValueError("One or more columns are invalid or inaccessible.")


def validate_columns(conn, schema: str, table: str, columns: list[str]) -> None:
    select_columns(accessible_columns(conn, schema, table), columns)
