from mcp.server.fastmcp import FastMCP

from database_mcp.database.overview import get_database_overview


def register_database_resources(mcp: FastMCP) -> None:
    """Register dynamic database information resources."""

    @mcp.resource(
        "database://overview",
        name="database_overview",
        description=(
            "Live database information, accessible schemas, "
            "object counts, storage and health indicators."
        ),
        mime_type="application/json",
    )
    async def database_overview() -> str:
        app = mcp.get_context().request_context.lifespan_context
        return await app.gate.run(lambda: get_database_overview(app.pool), resource=True)
