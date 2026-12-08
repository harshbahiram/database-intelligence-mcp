from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database import query as db_query
from database_mcp.security.errors import handle_tool_errors


def register_query_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    @handle_tool_errors
    def preview_table(
        ctx: Context,
        table: str,
        schema: str = "public",
        limit: int | None = None,
    ) -> dict:
        """Preview a limited sample of records from a database table."""

        app = ctx.request_context.lifespan_context

        return db_query.preview_table(
            pool=app.pool,
            settings=app.settings,
            table=table,
            schema=schema,
            limit=limit,
        )

    @mcp.tool()
    @handle_tool_errors
    def validate_query(
        ctx: Context,
        query: str,
    ) -> dict:
        """Validate PostgreSQL SQL without executing the query."""

        app = ctx.request_context.lifespan_context

        return db_query.validate_query(
            settings=app.settings,
            query=query,
        )

    @mcp.tool()
    @handle_tool_errors
    def execute_query(
        ctx: Context,
        query: str,
        limit: int | None = None,
    ) -> dict:
        """Execute a validated read-only PostgreSQL query."""

        app = ctx.request_context.lifespan_context

        return db_query.execute_query(
            pool=app.pool,
            settings=app.settings,
            query=query,
            limit=limit,
        )
