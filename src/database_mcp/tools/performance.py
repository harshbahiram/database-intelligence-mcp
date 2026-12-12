from mcp.server.fastmcp import Context, FastMCP

from database_mcp.contracts import ExplainResult, Row
from database_mcp.database import performance as db_performance
from database_mcp.security.runtime import database_tool


def register_performance_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    @database_tool
    def explain_query(
        ctx: Context,
        query: str,
    ) -> ExplainResult:
        """Retrieve an estimated PostgreSQL query execution plan."""

        app = ctx.request_context.lifespan_context

        return db_performance.explain_query(
            pool=app.pool,
            settings=app.settings,
            query=query,
        )

    @mcp.tool()
    @database_tool
    def analyze_indexes(
        ctx: Context,
        schema: str = "public",
        table: str | None = None,
    ) -> list[Row]:
        """Retrieve index definitions, properties and storage sizes."""

        app = ctx.request_context.lifespan_context

        return db_performance.analyze_indexes(
            pool=app.pool,
            schema=schema,
            table=table,
        )

    @mcp.tool()
    @database_tool
    def get_index_usage_summary(
        ctx: Context,
        schema: str = "public",
        table: str | None = None,
    ) -> Row:
        """Summarize index usage and potentially unused indexes."""

        app = ctx.request_context.lifespan_context

        return db_performance.get_index_usage_summary(
            pool=app.pool,
            schema=schema,
            table=table,
        )

    @mcp.tool()
    @database_tool
    def detect_missing_foreign_key_indexes(
        ctx: Context,
        schema: str = "public",
    ) -> Row:
        """Identify foreign keys without suitable supporting indexes."""

        app = ctx.request_context.lifespan_context

        return db_performance.detect_missing_foreign_key_indexes(
            pool=app.pool,
            schema=schema,
        )

    @mcp.tool()
    @database_tool
    def recommend_indexes(
        ctx: Context,
        schema: str = "public",
    ) -> Row:
        """Recommend index improvements without modifying the database."""

        app = ctx.request_context.lifespan_context

        return db_performance.recommend_indexes(
            pool=app.pool,
            schema=schema,
        )
