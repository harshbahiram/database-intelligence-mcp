from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server.fastmcp import Context, FastMCP
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.connection import create_pool
from database_mcp.database.health import check_connection


@dataclass
class AppContext:
    pool: ConnectionPool


@asynccontextmanager
async def lifespan(server: FastMCP) -> AsyncIterator[AppContext]:
    with create_pool(Settings()) as pool:
        pool.wait()
        yield AppContext(pool=pool)


mcp = FastMCP(
    "Database Intelligence MCP",
    lifespan=lifespan,
)


@mcp.tool()
def server_status() -> dict[str, str]:
    """Return the current MCP server status."""
    return {"status": "running"}


@mcp.tool()
def test_connection(ctx: Context) -> dict:
    """Verify database connectivity and retrieve connection information."""
    pool = ctx.request_context.lifespan_context.pool
    return check_connection(pool)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
