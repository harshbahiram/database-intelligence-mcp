from mcp.server.fastmcp import Context, FastMCP
from pydantic import RootModel

from database_mcp.contracts import Row, TableDescription
from database_mcp.database import schema as db_schema
from database_mcp.security.runtime import database_tool


def register_schema_tools(mcp: FastMCP) -> None:
    @mcp.tool()
    @database_tool
    def list_schemas(ctx: Context) -> list[Row]:
        """List accessible non-system database schemas."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.list_schemas(pool)

    @mcp.tool()
    @database_tool
    def list_tables(
        ctx: Context,
        schema: str = "public",
    ) -> list[Row]:
        """List accessible tables and views in a database schema."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.list_tables(pool, schema)

    @mcp.tool()
    @database_tool
    def describe_table(
        ctx: Context,
        table: str,
        schema: str = "public",
    ) -> RootModel[TableDescription]:
        """Retrieve table columns, data types, defaults and constraints."""
        pool = ctx.request_context.lifespan_context.pool
        return RootModel[TableDescription](db_schema.describe_table(pool, table, schema))

    @mcp.tool()
    @database_tool
    def get_relationships(
        ctx: Context,
        schema: str = "public",
    ) -> list[Row]:
        """Discover foreign key relationships between accessible tables."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.get_relationships(pool, schema)

    @mcp.tool()
    @database_tool
    def get_table_statistics(
        ctx: Context,
        table: str,
        schema: str = "public",
    ) -> Row:
        """Retrieve estimated row counts, storage and table usage statistics."""
        pool = ctx.request_context.lifespan_context.pool
        return db_schema.get_table_statistics(pool, table, schema)
