import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from dataclasses import dataclass

from mcp.server.fastmcp import Context, FastMCP
from pydantic_core import to_json

from database_mcp.config import Settings
from database_mcp.contracts import DatabasePool, Row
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
from database_mcp.security.errors import ResponseBudgetExceeded
from database_mcp.security.runtime import RequestGate, database_tool
from database_mcp.tools.audit import register_audit_tools
from database_mcp.tools.data_quality import register_data_quality_tools
from database_mcp.tools.health import register_health_tools
from database_mcp.tools.performance import register_performance_tools
from database_mcp.tools.query import register_query_tools
from database_mcp.tools.schema import register_schema_tools
from database_mcp.tools.visualization import register_visualization_tools


@dataclass
class AppContext:
    pool: DatabasePool
    settings: Settings
    gate: RequestGate


@asynccontextmanager
async def lifespan(
    server: FastMCP,
) -> AsyncIterator[AppContext]:
    # Pool workers log libpq exception text, which can contain connection details.

    def redact(record):
        record.msg, record.args, record.exc_info = "Database pool event", (), None
        return True

    with ExitStack() as stack:
        for name in ("psycopg", "psycopg.pool"):
            pool_log = logging.getLogger(name)
            pool_log.addFilter(redact)
            stack.callback(pool_log.removeFilter, redact)
        try:
            settings = Settings()
            pool = stack.enter_context(create_pool(settings))
            await asyncio.to_thread(pool.wait, settings.db_connect_timeout)
        except Exception:
            raise RuntimeError(
                "Database startup failed. Check configuration and reader grants."
            ) from None
        gate = RequestGate(settings)
        try:
            yield AppContext(pool, settings, gate)
        finally:
            await asyncio.gather(*gate.active, return_exceptions=True)


class DatabaseServer(FastMCP):
    def check_result_size(self, payload) -> None:
        try:
            request = self.get_context().request_context
        except ValueError:
            # Static discovery resources can also be inspected outside a session.
            return
        settings = request.lifespan_context.settings
        if len(to_json(payload, exclude_none=True, by_alias=True)) > settings.response_max_bytes:
            raise ResponseBudgetExceeded()

    async def read_resource(self, uri):
        contents = list(await super().read_resource(uri))
        self.check_result_size(
            {
                "contents": [
                    {"uri": str(uri), "mimeType": item.mime_type, "text": item.content}
                    for item in contents
                ]
            }
        )
        return contents

    async def call_tool(self, name, arguments):
        result = await super().call_tool(name, arguments)
        content, structured = result
        payload = {"content": content, "structuredContent": structured, "isError": False}
        self.check_result_size(payload)
        return result


mcp = DatabaseServer(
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
@database_tool
def test_connection(ctx: Context) -> Row:
    """Verify database connectivity and retrieve connection information."""
    pool = ctx.request_context.lifespan_context.pool
    return check_connection(pool)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
