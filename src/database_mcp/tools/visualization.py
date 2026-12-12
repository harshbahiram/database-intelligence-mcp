from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database.diagram import (
    generate_er_diagram as db_generate_er_diagram,
)
from database_mcp.security.errors import handle_tool_errors


def register_visualization_tools(mcp: FastMCP) -> None:
    """Register database visualization tools."""

    @mcp.tool()
    @handle_tool_errors
    def generate_er_diagram(
        ctx: Context,
        schema: str = "public",
        tables: list[str] | None = None,
        include_columns: bool = True,
        max_tables: int = 20,
    ) -> dict:
        """Generate a Mermaid ER diagram of database tables."""

        app = ctx.request_context.lifespan_context

        return db_generate_er_diagram(
            pool=app.pool,
            schema=schema,
            tables=tables,
            include_columns=include_columns,
            max_tables=max_tables,
        )
