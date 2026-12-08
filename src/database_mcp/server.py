from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server.fastmcp import Context, FastMCP
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.connection import create_pool
from database_mcp.database.health import check_connection
from database_mcp.prompts.analysis import register_analysis_prompts
from database_mcp.prompts.data_quality import (
    register_data_quality_prompts,
)
from database_mcp.prompts.performance import register_performance_prompts
from database_mcp.prompts.troubleshooting import (
    register_troubleshooting_prompts,
)
from database_mcp.resources.database import register_database_resources
from database_mcp.resources.schema import register_schema_resources
from database_mcp.resources.server import register_server_resources
from database_mcp.resources.table import register_table_resources
from database_mcp.tools.audit import register_audit_tools
from database_mcp.tools.data_quality import register_data_quality_tools
from database_mcp.tools.health import register_health_tools
from database_mcp.tools.performance import register_performance_tools
from database_mcp.tools.query import register_query_tools
from database_mcp.tools.schema import register_schema_tools
from database_mcp.tools.visualization import register_visualization_tools


@dataclass
class AppContext:
    pool: ConnectionPool
    settings: Settings


@asynccontextmanager
async def lifespan(
    server: FastMCP,
) -> AsyncIterator[AppContext]:
    settings = Settings()

    with create_pool(settings) as pool:
        pool.wait(timeout=settings.db_connect_timeout)

        yield AppContext(
            pool=pool,
            settings=settings,
        )


mcp = FastMCP(
    "Database Intelligence MCP",
    lifespan=lifespan,
)

register_schema_tools(mcp)
register_query_tools(mcp)
register_performance_tools(mcp)
register_data_quality_tools(mcp)
register_health_tools(mcp)
register_visualization_tools(mcp)
register_audit_tools(mcp)

register_server_resources(mcp)
register_database_resources(mcp)
register_schema_resources(mcp)
register_table_resources(mcp)

register_analysis_prompts(mcp)
register_performance_prompts(mcp)
register_data_quality_prompts(mcp)
register_troubleshooting_prompts(mcp)


@mcp.tool()
def server_status() -> dict[str, str]:
    """Return the current MCP server status."""
    return {
        "status": "running",
        "message": "Database Intelligence MCP is operational.",
    }


@mcp.tool()
def test_connection(ctx: Context) -> dict:
    """Verify database connectivity and retrieve connection information."""
    pool = ctx.request_context.lifespan_context.pool
    return check_connection(pool)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
