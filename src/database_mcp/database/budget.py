"""Bound user-controlled values on PostgreSQL before libpq receives them."""

from contextlib import closing

from psycopg import sql
from psycopg.rows import tuple_row

from database_mcp.config import Settings
from database_mcp.contracts import Row
from database_mcp.security.errors import DuplicateResultLabels, ResponseBudgetExceeded
from database_mcp.security.runtime import payload_size


def bounded_rows(
    conn, settings: Settings, query: sql.Composable, params=None, *, max_rows: int | None = None
) -> tuple[list[str], list[Row], bool]:
    # LIMIT 0 resolves labels and types, including SELECT *, without fetching records.
    description = conn.execute(sql.SQL("SELECT * FROM ({}) r LIMIT 0").format(query), params)
    columns = [column.name for column in description.description]
    if len(columns) != len(set(columns)):
        raise DuplicateResultLabels()

    # Keep native psycopg values and put the size indicator outside the user's names.
    checks = [
        sql.SQL("octet_length(r.*::text) <= {}").format(sql.Literal(settings.response_max_bytes))
    ]
    checks.extend(
        sql.SQL("coalesce(octet_length(({})::text), 0) <= {}").format(
            sql.Identifier("r", name), sql.Literal(settings.field_max_bytes)
        )
        for name in columns
    )
    # A synthetic alias list avoids collisions with the guard and the relation alias.
    aliases = [sql.Identifier(f"v{i}") for i in range(len(columns))]
    projections = [sql.SQL("CASE WHEN ok THEN {} END").format(alias) for alias in aliases]
    guarded = sql.SQL("SELECT {} FROM (SELECT r.*, {} AS ok FROM ({}) r OFFSET 0) guarded").format(
        sql.SQL(", ").join([sql.SQL("ok"), *projections]),
        sql.SQL(" AND ").join(checks),
        query,
    )
    # Alias the subquery columns by position, even for labels such as 'ok' or 'r'.
    guarded = guarded + sql.SQL("({})").format(sql.SQL(", ").join([*aliases, sql.Identifier("ok")]))
    rows: list[Row] = []
    size = payload_size(columns, settings)
    with conn.cursor(row_factory=tuple_row) as cursor:
        with closing(cursor.stream(guarded, params)) as stream:
            for ok, *values in stream:
                if max_rows is not None and len(rows) == max_rows:
                    return columns, rows, True
                if not ok:
                    raise ResponseBudgetExceeded()
                row = dict(zip(columns, values, strict=True))
                size += payload_size(row, settings) + 1
                if size > settings.response_max_bytes:
                    raise ResponseBudgetExceeded()
                rows.append(row)
    return columns, rows, False
