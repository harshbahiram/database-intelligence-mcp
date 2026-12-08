from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database.health import (
    get_database_health as db_get_database_health,
)


def register_health_tools(mcp: FastMCP) -> None:
    """Register database operational monitoring tools."""

    @mcp.tool()
    def get_database_health(ctx: Context) -> dict:
        """Analyze database health and operational indicators."""

        app = ctx.request_context.lifespan_context

        return db_get_database_health(app.pool)