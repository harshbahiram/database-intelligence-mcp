from mcp.server.fastmcp import Context, FastMCP
from database_mcp.database import performance as db_performance


def register_performance_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    def explain_query(
        ctx: Context,
        query: str,
    ) -> dict:
        """Retrieve an estimated PostgreSQL query execution plan."""

        app = ctx.request_context.lifespan_context

        return db_performance.explain_query(
            pool=app.pool,
            settings=app.settings,
            query=query,
        )
