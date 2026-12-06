from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database import query as db_query


def register_query_tools(mcp: FastMCP) -> None:
    @mcp.tool()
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
