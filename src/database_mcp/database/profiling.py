from psycopg import sql
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.data_quality import (
    calculate_percentage,
    validate_columns,
)
from database_mcp.database.query import resolve_limit


NUMERIC_TYPES = frozenset({
    "int2",
    "int4",
    "int8",
    "float4",
    "float8",
    "numeric",
})

TEXT_TYPES = frozenset({
    "text",
    "varchar",
    "bpchar",
})

TEMPORAL_TYPES = frozenset({
    "date",
    "timestamp",
    "timestamptz",
})

COMPARABLE_TYPES = (
    NUMERIC_TYPES
    | TEXT_TYPES
    | TEMPORAL_TYPES
    | {"bool", "uuid"}
)


def classify_column_type(type_name: str) -> str:
    """Classify supported PostgreSQL column types."""

    if type_name in NUMERIC_TYPES:
        return "numeric"

    if type_name in TEXT_TYPES:
        return "text"

    if type_name in TEMPORAL_TYPES:
        return "temporal"

    if type_name == "bool":
        return "boolean"

    return "other"


def get_column_type(
    conn,
    schema: str,
    table: str,
    column: str,
) -> str:
    """Retrieve the PostgreSQL column type."""

    query = """
        SELECT
            CASE
                WHEN tn.nspname = 'pg_catalog'
                THEN t.typname::text
                ELSE tn.nspname || '.' || t.typname
            END AS type_name
        FROM pg_catalog.pg_attribute a
        JOIN pg_catalog.pg_class c
            ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace n
            ON n.oid = c.relnamespace
        JOIN pg_catalog.pg_type t
            ON t.oid = a.atttypid
        JOIN pg_catalog.pg_namespace tn
            ON tn.oid = t.typnamespace
        WHERE n.nspname = %s
          AND c.relname = %s
          AND a.attname = %s
          AND a.attnum > 0
          AND NOT a.attisdropped
    """

    result = conn.execute(
        query,
        (schema, table, column),
    ).fetchone()

    if result is None:
        raise ValueError("Column not found.")

    return result["type_name"]


def build_profile_expressions(
    column: sql.Identifier,
    type_name: str,
) -> list[sql.Composable]:
    """Build aggregate expressions for the column type."""

    expressions = [
        sql.SQL("COUNT(*) AS total_rows"),
        sql.SQL(
            "COUNT(*) FILTER (WHERE {} IS NOT NULL) AS non_null_count"
        ).format(column),
    ]

    if type_name in COMPARABLE_TYPES:
        expressions.append(
            sql.SQL(
                "COUNT(DISTINCT {}) AS distinct_count"
            ).format(column)
        )

    category = classify_column_type(type_name)

    if category in {"numeric", "temporal"}:
        expressions.extend([
            sql.SQL("MIN({}) AS minimum").format(column),
            sql.SQL("MAX({}) AS maximum").format(column),
        ])

    if category == "numeric":
        expressions.extend([
            sql.SQL("AVG({}) AS mean").format(column),
            sql.SQL(
                "STDDEV_POP({}) AS standard_deviation"
            ).format(column),
        ])

    if category == "text":
        expressions.extend([
            sql.SQL(
                "MIN(CHAR_LENGTH({})) AS min_length"
            ).format(column),
            sql.SQL(
                "MAX(CHAR_LENGTH({})) AS max_length"
            ).format(column),
            sql.SQL(
                "AVG(CHAR_LENGTH({})) AS avg_length"
            ).format(column),
            sql.SQL("""
                COUNT(*) FILTER (
                    WHERE CHAR_LENGTH({}) = 0
                ) AS empty_count
            """).format(column),
            sql.SQL("""
                COUNT(*) FILTER (
                    WHERE {}::text ~ '^[[:space:]]+$'
                ) AS whitespace_count
            """).format(column),
        ])

    return expressions


def profile_column(
    pool: ConnectionPool,
    settings: Settings,
    table: str,
    column: str,
    schema: str = "public",
    top_values_limit: int = 10,
    include_top_values: bool = False,
) -> dict:
    """Generate statistical and distribution metrics for a column."""

    limit = resolve_limit(settings, top_values_limit)

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                "SET TRANSACTION ISOLATION LEVEL "
                "REPEATABLE READ, READ ONLY"
            )

            validate_columns(
                conn,
                schema,
                table,
                [column],
            )

            type_name = get_column_type(
                conn,
                schema,
                table,
                column,
            )

            identifier = sql.Identifier(column)
            relation = sql.Identifier(schema, table)

            expressions = build_profile_expressions(
                identifier,
                type_name,
            )

            query = sql.SQL(
                "SELECT {} FROM {}"
            ).format(
                sql.SQL(", ").join(expressions),
                relation,
            )

            statistics = conn.execute(query).fetchone()

            top_values = []

            if (
                include_top_values
                and type_name in COMPARABLE_TYPES
            ):
                distribution_query = sql.SQL("""
                    SELECT
                        {} AS value,
                        COUNT(*) AS frequency
                    FROM {}
                    WHERE {} IS NOT NULL
                    GROUP BY {}
                    ORDER BY frequency DESC, value ASC
                    LIMIT %s
                """).format(
                    identifier,
                    relation,
                    identifier,
                    identifier,
                )

                top_values = conn.execute(
                    distribution_query,
                    (limit,),
                ).fetchall()

    total_rows = statistics.pop("total_rows")
    non_null_count = statistics.pop("non_null_count")
    distinct_count = statistics.pop("distinct_count", None)

    for item in top_values:
        item["percentage"] = calculate_percentage(
            item["frequency"],
            non_null_count,
        )

    return {
        "schema": schema,
        "table": table,
        "column": column,
        "data_type": type_name,
        "category": classify_column_type(type_name),
        "total_rows": total_rows,
        "non_null_count": non_null_count,
        "null_count": total_rows - non_null_count,
        "completeness_percentage": calculate_percentage(
            non_null_count,
            total_rows,
        ),
        "distinct_count": distinct_count,
        "uniqueness_percentage": (
            calculate_percentage(
                distinct_count,
                non_null_count,
            )
            if distinct_count is not None
            else None
        ),
        "statistics": statistics,
        "top_values": top_values,
        "top_values_included": (
            include_top_values
            and type_name in COMPARABLE_TYPES
        ),
        "top_values_limit": limit,
    }