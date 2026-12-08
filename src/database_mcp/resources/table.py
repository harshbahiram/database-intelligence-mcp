import json
from urllib.parse import quote, unquote

from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database.table_overview import get_table_overview


def register_table_resources(mcp: FastMCP) -> None:
    """Register dynamic table metadata resources."""

    @mcp.resource(
        "database://schemas/{schema}/tables/{table}",
        name="table_overview",
        description=(
            "Retrieve table columns, constraints, indexes, "
            "relationships and estimated statistics."
        ),
        mime_type="application/json",
    )
    def table_overview(
        schema: str,
        table: str,
        ctx: Context,
    ) -> str:
        app = ctx.request_context.lifespan_context

        schema = unquote(schema)
        table = unquote(table)

        result = get_table_overview(
            pool=app.pool,
            schema=schema,
            table=table,
        )

        schema_path = quote(schema, safe="")
        table_path = quote(table, safe="")

        result["links"] = {
            "self": (
                f"database://schemas/{schema_path}"
                f"/tables/{table_path}"
            ),
            "schema": f"database://schemas/{schema_path}",
            "database": "database://overview",
        }

        return json.dumps(result)