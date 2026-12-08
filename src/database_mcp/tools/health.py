from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database.health import (
    get_database_health as db_get_database_health,
)
from database_mcp.database.storage import (
    get_database_size as db_get_database_size,
)
from database_mcp.database.connections import (
    get_active_connections as db_get_active_connections,
)
from database_mcp.database.maintenance import (
    analyze_table_maintenance as db_analyze_table_maintenance,
)



def register_health_tools(mcp: FastMCP) -> None:
    """Register database operational monitoring tools."""

    @mcp.tool()
    def get_database_health(ctx: Context) -> dict:
        """Analyze database health and operational indicators."""

        app = ctx.request_context.lifespan_context

        return db_get_database_health(app.pool)

    @mcp.tool()
    def get_database_size(
        ctx: Context,
        schema: str | None = None,
        limit: int | None = None,
    ) -> dict:
        """Analyze database, schema, table and index storage."""

        app = ctx.request_context.lifespan_context

        return db_get_database_size(
            pool=app.pool,
            settings=app.settings,
            schema=schema,
            limit=limit,
        )

    @mcp.tool()
    def get_active_connections(
        ctx: Context,
        state: str | None = None,
        limit: int | None = None,
        long_query_seconds: int = 60,
        long_transaction_seconds: int = 300,
        idle_transaction_seconds: int = 60,
    ) -> dict:
        """Monitor database sessions and connection health."""

        app = ctx.request_context.lifespan_context

        return db_get_active_connections(
            pool=app.pool,
            settings=app.settings,
            state=state,
            limit=limit,
            long_query_seconds=long_query_seconds,
            long_transaction_seconds=long_transaction_seconds,
            idle_transaction_seconds=idle_transaction_seconds,
        )

    @mcp.tool()
    def analyze_table_maintenance(
        ctx: Context,
        schema: str = "public",
        table: str | None = None,
        limit: int | None = None,
    ) -> dict:
        """Analyze table maintenance and autovacuum statistics."""

        app = ctx.request_context.lifespan_context

        return db_analyze_table_maintenance(
            pool=app.pool,
            settings=app.settings,
            schema=schema,
            table=table,
            limit=limit,
        )