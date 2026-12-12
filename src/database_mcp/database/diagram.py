from database_mcp.contracts import DatabasePool, Row
from database_mcp.database.schema import get_relationships
from database_mcp.security.schema import validate_schema_name
from database_mcp.visualization.er_diagram import (
    generate_mermaid_er,
    infer_cardinality,
)

MAX_DIAGRAM_TABLES = 50


def generate_er_diagram(
    pool: DatabasePool,
    schema: str = "public",
    tables: list[str] | None = None,
    include_columns: bool = True,
    max_tables: int = 20,
    *,
    relationships: list[dict] | None = None,
) -> Row:
    """Generate an ER diagram from accessible database metadata."""

    if not 1 <= max_tables <= MAX_DIAGRAM_TABLES:
        raise ValueError(f"max_tables must be between 1 and {MAX_DIAGRAM_TABLES}.")

    validate_schema_name(schema)

    if tables is not None:
        if not tables:
            raise ValueError("At least one table is required.")

        if len(tables) != len(set(tables)):
            raise ValueError("Duplicate table names are not allowed.")

    tables_query = """
        SELECT
            c.oid AS table_oid,
            n.nspname AS schema,
            c.relname AS table

        FROM pg_catalog.pg_class c

        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace

        WHERE n.nspname = %s
          AND c.relkind IN ('r', 'p')
          AND c.relpersistence IN ('p', 'u')
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_table_privilege(c.oid, 'SELECT')

        ORDER BY c.relname
    """

    columns_query = """
        SELECT
            a.attrelid AS table_oid,
            a.attname AS column_name,

            pg_catalog.format_type(
                a.atttypid,
                a.atttypmod
            ) AS data_type,

            CASE
                WHEN a.attnotnull THEN 'NO'
                ELSE 'YES'
            END AS is_nullable

        FROM pg_catalog.pg_attribute a

        WHERE a.attrelid = ANY(%s::oid[])
          AND a.attnum > 0
          AND NOT a.attisdropped

        ORDER BY a.attrelid, a.attnum
    """

    keys_query = """
        SELECT
            c.conrelid AS table_oid,
            c.contype AS constraint_type,

            ARRAY_AGG(
                a.attname::text
                ORDER BY k.position
            ) AS columns

        FROM pg_catalog.pg_constraint c

        CROSS JOIN LATERAL unnest(
            c.conkey
        ) WITH ORDINALITY AS k(attnum, position)

        JOIN pg_catalog.pg_attribute a
            ON a.attrelid = c.conrelid
            AND a.attnum = k.attnum

        WHERE c.conrelid = ANY(%s::oid[])
          AND c.contype IN ('p', 'u', 'f')

        GROUP BY c.oid, c.conrelid, c.contype

        ORDER BY c.conrelid, c.oid
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")

            available = conn.execute(
                tables_query,
                (schema,),
            ).fetchall()

            available_names = {item["table"] for item in available}

            if tables is not None:
                unknown = set(tables) - available_names

                if unknown:
                    raise ValueError(
                        "Tables not found or inaccessible: " + ", ".join(sorted(unknown))
                    )

                available = [item for item in available if item["table"] in tables]

            total_tables = len(available)
            selected = available[:max_tables]

            table_oids = [item["table_oid"] for item in selected]

            columns = conn.execute(
                columns_query,
                (table_oids,),
            ).fetchall()

            keys = conn.execute(
                keys_query,
                (table_oids,),
            ).fetchall()

    columns_by_table: dict[int, list[dict]] = {}
    keys_by_table: dict[int, list[dict]] = {}

    for column in columns:
        columns_by_table.setdefault(
            column["table_oid"],
            [],
        ).append(column)

    for key in keys:
        keys_by_table.setdefault(
            key["table_oid"],
            [],
        ).append(key)

    entities = []

    for item in selected:
        table_oid = item["table_oid"]

        table_keys = keys_by_table.get(
            table_oid,
            [],
        )

        primary_keys = {
            name for key in table_keys if key["constraint_type"] == "p" for name in key["columns"]
        }

        foreign_keys = {
            name for key in table_keys if key["constraint_type"] == "f" for name in key["columns"]
        }

        unique_columns = {
            key["columns"][0]
            for key in table_keys
            if key["constraint_type"] == "u" and len(key["columns"]) == 1
        }

        unique_keys = [key["columns"] for key in table_keys if key["constraint_type"] in {"p", "u"}]

        attributes = []

        for column in columns_by_table.get(table_oid, []):
            name = column["column_name"]

            attributes.append(
                {
                    "column_name": name,
                    "data_type": column["data_type"],
                    "is_nullable": column["is_nullable"],
                    "is_primary_key": name in primary_keys,
                    "is_foreign_key": name in foreign_keys,
                    "is_unique_key": name in unique_columns,
                }
            )

        entities.append(
            {
                "schema": item["schema"],
                "table": item["table"],
                "columns": attributes,
                "unique_keys": unique_keys,
            }
        )

    entity_map = {(entity["schema"], entity["table"]): entity for entity in entities}

    catalog_relationships = (
        get_relationships(pool, schema) if relationships is None else relationships
    )
    relationships = []

    for relationship in catalog_relationships:
        source = (
            relationship["source_schema"],
            relationship["source_table"],
        )

        target = (
            relationship["target_schema"],
            relationship["target_table"],
        )

        if source not in entity_map or target not in entity_map:
            continue

        relationships.append(
            {
                **relationship,
                **infer_cardinality(
                    relationship,
                    entity_map[source],
                ),
            }
        )

    mermaid = generate_mermaid_er(
        entities=entities,
        relationships=relationships,
        include_columns=include_columns,
    )

    return {
        "schema": schema,
        "format": "mermaid",
        "total_tables": total_tables,
        "included_tables": len(entities),
        "relationship_count": len(relationships),
        "column_count": sum(len(entity["columns"]) for entity in entities),
        "include_columns": include_columns,
        "max_tables": max_tables,
        "truncated": total_tables > max_tables,
        "entities": [
            entity
            if include_columns
            else {
                "schema": entity["schema"],
                "table": entity["table"],
            }
            for entity in entities
        ],
        "relationships": relationships,
        "diagram": mermaid,
        "note": (
            "Cardinality is inferred from declared constraints "
            "and column nullability. Only relationships between "
            "included entities are rendered. Database identifiers "
            "may be sanitized for Mermaid compatibility. "
            "Metadata may be collected across separate snapshots."
        ),
    }
