from urllib.parse import quote, unquote

from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database.schema_overview import (
    discover_schemas,
    get_schema_overview,
)


def register_schema_resources(mcp: FastMCP) -> None:
    """Register schema discovery and metadata resources."""

    @mcp.resource(
        "database://schemas",
        name="database_schemas",
        description="Discover accessible database schemas.",
        mime_type="application/json",
    )
    async def database_schemas() -> str:
        app = mcp.get_context().request_context.lifespan_context
        return await app.gate.run(lambda: schema_index(app.pool), resource=True)

    @mcp.resource(
        "database://schemas/{schema}",
        name="schema_overview",
        description=(
            "Retrieve accessible objects and foreign key relationships for a database schema."
        ),
        mime_type="application/json",
    )
    async def schema_overview(schema: str, ctx: Context) -> str:
        app = ctx.request_context.lifespan_context
        return await app.gate.run(lambda: schema_details(app.pool, schema), resource=True)


def schema_details(pool, schema):
    result = get_schema_overview(pool, unquote(schema))
    schema_path = quote(result["schema"], safe="")

    for item in result["objects"]:
        if item["object_type"] in {"table", "partitioned_table"}:
            table_path = quote(item["name"], safe="")

            item["uri"] = f"database://schemas/{schema_path}/tables/{table_path}"

    return result


def schema_index(pool):
    schemas = discover_schemas(pool)
    return {
        "total_schemas": len(schemas),
        "schemas": [
            {
                "schema": item["schema"],
                "uri": ("database://schemas/" + quote(item["schema"], safe="")),
            }
            for item in schemas
        ],
    }
