from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database import schema as db_schema
from database_mcp.security.errors import handle_tool_errors


def register_schema_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    @handle_tool_errors
    def list_schemas(ctx: Context) -> list[dict]:
        """List accessible non-system database schemas."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.list_schemas(pool)

    @mcp.tool()
    @handle_tool_errors
    def list_tables(
        ctx: Context,
        schema: str = "public",
    ) -> list[dict]:
        """List accessible tables and views in a database schema."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.list_tables(pool, schema)

    @mcp.tool()
    @handle_tool_errors
    def describe_table(
        ctx: Context,
        table: str,
        schema: str = "public",
    ) -> dict:
        """Retrieve table columns, data types, defaults and constraints."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.describe_table(pool, table, schema)

    @mcp.tool()
    def get_relationships(
        ctx: Context,
        schema: str = "public",
    ) -> list[dict]:
        """Discover foreign key relationships between accessible tables."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.get_relationships(pool, schema)

    @mcp.tool()
    @handle_tool_errors
    def get_table_statistics(
        ctx: Context,
        table: str,
        schema: str = "public",
    ) -> dict:
        """Retrieve estimated row counts, storage and table usage statistics."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.get_table_statistics(pool, table, schema)
