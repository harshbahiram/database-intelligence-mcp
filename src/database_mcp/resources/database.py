import json

from mcp.server.fastmcp import FastMCP

from database_mcp.config import Settings
from database_mcp.database.connection import create_pool
from database_mcp.database.overview import get_database_overview


def register_database_resources(mcp: FastMCP) -> None:
    """Register dynamic database information resources."""

    @mcp.resource(
        "database://overview",
        name="database_overview",
        description=(
            "Live database information, accessible schemas, "
            "object counts, storage and health indicators."
        ),
        mime_type="application/json",
    )
    def database_overview() -> str:
        settings = Settings()

        with create_pool(settings) as pool:
            pool.wait(timeout=settings.db_connect_timeout)
            result = get_database_overview(pool)

        return json.dumps(result)
