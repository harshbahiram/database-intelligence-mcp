from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database.health import (
    get_database_health as db_get_database_health,
)
from database_mcp.database.storage import (
    get_database_size as db_get_database_size,
)

def register_health_tools(mcp: FastMCP) -> None:
    """Register database operational monitoring tools."""

    @mcp.tool()
    def get_database_health(ctx: Context) -> dict:
        """Analyze database health and operational indicators."""

        app = ctx.request_context.lifespan_context

        return db_get_database_health(app.pool)

    @mcp.tool()
    def get_database_size(
        ctx: Context,
        schema: str | None = None,
        limit: int | None = None,
    ) -> dict:
        """Analyze database, schema, table and index storage."""

        app = ctx.request_context.lifespan_context

        return db_get_database_size(
            pool=app.pool,
            settings=app.settings,
            schema=schema,
            limit=limit,
        )