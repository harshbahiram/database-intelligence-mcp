from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database import data_quality as db_quality


def register_data_quality_tools(mcp: FastMCP) -> None:

    @mcp.tool()
    def detect_duplicates(
        ctx: Context,
        table: str,
        columns: list[str],
        schema: str = "public",
        limit: int | None = None,
    ) -> dict:
        """Detect duplicate records based on selected columns."""

        app = ctx.request_context.lifespan_context

        return db_quality.detect_duplicates(
            pool=app.pool,
            settings=app.settings,
            table=table,
            columns=columns,
            schema=schema,
            limit=limit,
        )