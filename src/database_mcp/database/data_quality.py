from psycopg import sql
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.query import resolve_limit


def validate_columns(
    conn,
    schema: str,
    table: str,
    columns: list[str],
) -> None:
    """Validate table accessibility and selected columns."""

    if not columns:
        raise ValueError("At least one column is required.")

    if len(columns) != len(set(columns)):
        raise ValueError("Column names must be unique.")

    if schema.lower() == "information_schema" or schema.lower().startswith("pg_"):
        raise ValueError("System schemas are not allowed.")

    query = """
        SELECT a.attname AS column_name
        FROM pg_catalog.pg_attribute a
        JOIN pg_catalog.pg_class c
            ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace
        WHERE n.nspname = %s
          AND c.relname = %s
          AND c.relkind IN ('r', 'p')
          AND a.attnum > 0
          AND NOT a.attisdropped
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_column_privilege(c.oid, a.attnum, 'SELECT')
    """

    rows = conn.execute(query, (schema, table)).fetchall()

    accessible_columns = {row["column_name"] for row in rows}

    if not accessible_columns:
        raise ValueError(f"Table '{schema}.{table}' not found or inaccessible.")

    if not set(columns).issubset(accessible_columns):
        raise ValueError("One or more columns are invalid or inaccessible.")


def detect_duplicates(
    pool: ConnectionPool,
    settings: Settings,
    table: str,
    columns: list[str],
    schema: str = "public",
    limit: int | None = None,
) -> dict:
    """Detect duplicate groups using selected table columns."""

    limit = resolve_limit(settings, limit)

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")

            validate_columns(
                conn,
                schema,
                table,
                columns,
            )

            relation = sql.Identifier(schema, table)

            selected_columns = sql.SQL(", ").join(sql.Identifier(column) for column in columns)

            count_alias = "_mcp_occurrences"

            while count_alias in columns:
                count_alias += "_"

            grouped_query = sql.SQL("""
                SELECT {}, COUNT(*) AS {}
                FROM {}
                GROUP BY {}
                HAVING COUNT(*) > 1
            """).format(
                selected_columns,
                sql.Identifier(count_alias),
                relation,
                selected_columns,
            )

            summary_query = sql.SQL("""
                SELECT
                    COUNT(*) AS duplicate_groups,
                    COALESCE(SUM({}), 0)::bigint
                        AS affected_rows,
                    COALESCE(SUM({} - 1), 0)::bigint
                        AS excess_duplicate_rows
                FROM ({}) AS duplicate_data
            """).format(
                sql.Identifier(count_alias),
                sql.Identifier(count_alias),
                grouped_query,
            )

            summary = conn.execute(summary_query).fetchone()

            sample_query = sql.SQL("""
                {}
                ORDER BY {} DESC
                LIMIT %s
            """).format(
                grouped_query,
                sql.Identifier(count_alias),
            )

            rows = conn.execute(
                sample_query,
                (limit,),
            ).fetchall()

    groups = [
        {
            "values": {column: row[column] for column in columns},
            "occurrences": row[count_alias],
        }
        for row in rows
    ]

    return {
        "schema": schema,
        "table": table,
        "columns": columns,
        **summary,
        "groups": groups,
        "returned_groups": len(groups),
        "limit": limit,
        "truncated": summary["duplicate_groups"] > limit,
    }


def calculate_percentage(
    count: int,
    total: int,
) -> float | None:
    """Calculate a percentage when the denominator is nonzero."""

    if total == 0:
        return None

    return round(count / total * 100, 2)


def detect_null_values(
    pool: ConnectionPool,
    table: str,
    columns: list[str] | None = None,
    schema: str = "public",
) -> dict:
    """Analyze missing values in accessible table columns."""

    metadata_query = """
        SELECT
            a.attname AS column_name,
            NOT a.attnotnull AS is_nullable
        FROM pg_catalog.pg_attribute a
        JOIN pg_catalog.pg_class c
            ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace
        WHERE n.nspname = %s
          AND c.relname = %s
          AND c.relkind IN ('r', 'p')
          AND a.attnum > 0
          AND NOT a.attisdropped
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_column_privilege(c.oid, a.attnum, 'SELECT')
        ORDER BY a.attnum
    """

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")

            metadata = conn.execute(
                metadata_query,
                (schema, table),
            ).fetchall()

            nullable = {row["column_name"]: row["is_nullable"] for row in metadata}

            if columns is None:
                columns = list(nullable)

            validate_columns(
                conn,
                schema,
                table,
                columns,
            )

            null_conditions = [
                sql.SQL("{} IS NULL").format(sql.Identifier(column)) for column in columns
            ]

            expressions = [
                sql.SQL("COUNT(*) FILTER (WHERE {}) AS {}").format(
                    condition,
                    sql.Identifier(f"null_{index}"),
                )
                for index, condition in enumerate(null_conditions)
            ]

            query = sql.SQL("""
                SELECT
                    COUNT(*) AS total_rows,
                    COUNT(*) FILTER (WHERE {})
                        AS incomplete_rows,
                    {}
                FROM {}
            """).format(
                sql.SQL(" OR ").join(null_conditions),
                sql.SQL(", ").join(expressions),
                sql.Identifier(schema, table),
            )

            result = conn.execute(query).fetchone()

    total_rows = result["total_rows"]
    incomplete_rows = result["incomplete_rows"]

    profiles = []

    for index, column in enumerate(columns):
        null_count = result[f"null_{index}"]
        non_null_count = total_rows - null_count

        profiles.append(
            {
                "column": column,
                "is_nullable": nullable[column],
                "null_count": null_count,
                "non_null_count": non_null_count,
                "null_percentage": calculate_percentage(
                    null_count,
                    total_rows,
                ),
                "completeness_percentage": calculate_percentage(
                    non_null_count,
                    total_rows,
                ),
            }
        )

    total_cells = total_rows * len(columns)

    missing_cells = sum(profile["null_count"] for profile in profiles)

    return {
        "schema": schema,
        "table": table,
        "total_rows": total_rows,
        "total_columns": len(columns),
        "total_cells": total_cells,
        "missing_cells": missing_cells,
        "complete_rows": total_rows - incomplete_rows,
        "incomplete_rows": incomplete_rows,
        "columns_with_nulls": sum(profile["null_count"] > 0 for profile in profiles),
        "overall_completeness": calculate_percentage(
            total_cells - missing_cells,
            total_cells,
        ),
        "columns": profiles,
    }


def detect_orphan_records(
    pool: ConnectionPool,
    settings: Settings,
    source_table: str,
    source_columns: list[str],
    target_table: str,
    target_columns: list[str],
    source_schema: str = "public",
    target_schema: str = "public",
    match_type: str = "simple",
    limit: int | None = None,
) -> dict:
    """Detect invalid references between two accessible tables."""

    limit = resolve_limit(settings, limit)
    match_type = match_type.lower()

    if match_type not in {"simple", "full"}:
        raise ValueError("Match type must be simple or full.")

    if len(source_columns) != len(target_columns):
        raise ValueError("Source and target column counts must match.")

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")

            validate_columns(
                conn,
                source_schema,
                source_table,
                source_columns,
            )

            validate_columns(
                conn,
                target_schema,
                target_table,
                target_columns,
            )

            source = sql.Identifier(
                source_schema,
                source_table,
            )

            target = sql.Identifier(
                target_schema,
                target_table,
            )

            source_keys = [sql.Identifier("s", column) for column in source_columns]

            target_keys = [sql.Identifier("t", column) for column in target_columns]

            all_not_null = sql.SQL(" AND ").join(
                sql.SQL("{} IS NOT NULL").format(key) for key in source_keys
            )

            all_null = sql.SQL(" AND ").join(
                sql.SQL("{} IS NULL").format(key) for key in source_keys
            )

            equality_conditions = sql.SQL(" AND ").join(
                sql.SQL("{} = {}").format(
                    source_key,
                    target_key,
                )
                for source_key, target_key in zip(
                    source_keys,
                    target_keys,
                    strict=True,
                )
            )

            missing_reference = sql.SQL("""
                NOT EXISTS (
                    SELECT 1
                    FROM {} AS t
                    WHERE {}
                )
            """).format(
                target,
                equality_conditions,
            )

            if match_type == "simple":
                eligible = sql.SQL("({})").format(all_not_null)

                invalid = sql.SQL("({}) AND ({})").format(
                    all_not_null,
                    missing_reference,
                )

            else:
                eligible = sql.SQL("NOT ({})").format(all_null)

                invalid = sql.SQL("""
                    NOT ({})
                    AND (
                        NOT ({})
                        OR ({})
                    )
                """).format(
                    all_null,
                    all_not_null,
                    missing_reference,
                )

            summary_query = sql.SQL("""
                SELECT
                    COUNT(*) AS total_rows,
                    COUNT(*) FILTER (WHERE {})
                        AS checked_rows,
                    COUNT(*) FILTER (WHERE {})
                        AS orphan_rows
                FROM {} AS s
            """).format(
                eligible,
                invalid,
                source,
            )

            summary = conn.execute(summary_query).fetchone()

            sample_query = sql.SQL("""
                SELECT {}
                FROM {} AS s
                WHERE {}
                LIMIT %s
            """).format(
                sql.SQL(", ").join(source_keys),
                source,
                invalid,
            )

            samples = conn.execute(
                sample_query,
                (limit,),
            ).fetchall()

    total_rows = summary["total_rows"]
    checked_rows = summary["checked_rows"]
    orphan_rows = summary["orphan_rows"]

    return {
        "source_schema": source_schema,
        "source_table": source_table,
        "source_columns": source_columns,
        "target_schema": target_schema,
        "target_table": target_table,
        "target_columns": target_columns,
        "match_type": match_type,
        "total_rows": total_rows,
        "checked_rows": checked_rows,
        "skipped_null_rows": total_rows - checked_rows,
        "valid_rows": checked_rows - orphan_rows,
        "orphan_rows": orphan_rows,
        "orphan_percentage": calculate_percentage(
            orphan_rows,
            checked_rows,
        ),
        "samples": samples,
        "returned_samples": len(samples),
        "limit": limit,
        "truncated": orphan_rows > limit,
    }
