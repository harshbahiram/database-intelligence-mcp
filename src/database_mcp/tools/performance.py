from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database import performance as db_performance
from database_mcp.security.errors import handle_tool_errors


def register_performance_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    @handle_tool_errors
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

    @mcp.tool()
    @handle_tool_errors
    def analyze_indexes(
        ctx: Context,
        schema: str = "public",
        table: str | None = None,
    ) -> list[dict]:
        """Retrieve index definitions, properties and storage sizes."""

        app = ctx.request_context.lifespan_context

        return db_performance.analyze_indexes(
            pool=app.pool,
            schema=schema,
            table=table,
        )

    @mcp.tool()
    @handle_tool_errors
    def get_index_usage_summary(
        ctx: Context,
        schema: str = "public",
        table: str | None = None,
    ) -> dict:
        """Summarize index usage and potentially unused indexes."""

        app = ctx.request_context.lifespan_context

        return db_performance.get_index_usage_summary(
            pool=app.pool,
            schema=schema,
            table=table,
        )

    @mcp.tool()
    @handle_tool_errors
    def detect_missing_foreign_key_indexes(
        ctx: Context,
        schema: str = "public",
    ) -> dict:
        """Identify foreign keys without suitable supporting indexes."""

        app = ctx.request_context.lifespan_context

        return db_performance.detect_missing_foreign_key_indexes(
            pool=app.pool,
            schema=schema,
        )

    @mcp.tool()
    @handle_tool_errors
    def recommend_indexes(
        ctx: Context,
        schema: str = "public",
    ) -> dict:
        """Recommend index improvements without modifying the database."""

        app = ctx.request_context.lifespan_context

        return db_performance.recommend_indexes(
            pool=app.pool,
            schema=schema,
        )
