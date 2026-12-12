from mcp.server.fastmcp import Context, FastMCP
from pydantic import RootModel

from database_mcp.contracts import PreviewResult, QueryResult, Row
from database_mcp.database import query as db_query
from database_mcp.security.runtime import database_tool


def register_query_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    @database_tool
    def preview_table(
        ctx: Context,
        table: str,
        schema: str = "public",
        limit: int | None = None,
    ) -> RootModel[PreviewResult]:
        """Preview a limited sample of records from a database table."""

        app = ctx.request_context.lifespan_context

        return RootModel[PreviewResult](
            db_query.preview_table(
                pool=app.pool,
                settings=app.settings,
                table=table,
                schema=schema,
                limit=limit,
            )
        )

    @mcp.tool()
    @database_tool
    def validate_query(
        ctx: Context,
        query: str,
    ) -> Row:
        """Validate PostgreSQL SQL without executing the query."""

        app = ctx.request_context.lifespan_context

        return db_query.validate_query(
            settings=app.settings,
            query=query,
        )

    @mcp.tool()
    @database_tool
    def execute_query(
        ctx: Context,
        query: str,
        limit: int | None = None,
    ) -> QueryResult:
        """Execute a validated read-only PostgreSQL query."""

        app = ctx.request_context.lifespan_context

        return db_query.execute_query(
            pool=app.pool,
            settings=app.settings,
            query=query,
            limit=limit,
        )
