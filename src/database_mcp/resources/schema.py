import json
from urllib.parse import quote, unquote

from mcp.server.fastmcp import FastMCP

from database_mcp.config import Settings
from database_mcp.database.connection import create_pool
from database_mcp.database.schema_overview import (
    discover_schemas,
    get_schema_overview,
)


def register_schema_resources(mcp: FastMCP) -> None:
    """Register schema discovery and metadata resources."""

    @mcp.resource(
        "database://schemas",
        name="database_schemas",
        description="Discover accessible database schemas.",
        mime_type="application/json",
    )
    def database_schemas() -> str:
        settings = Settings()

        with create_pool(settings) as pool:
            pool.wait(timeout=settings.db_connect_timeout)
            schemas = discover_schemas(pool)

        return json.dumps({
            "total_schemas": len(schemas),
            "schemas": [
                {
                    "schema": item["schema"],
                    "uri": (
                        "database://schemas/"
                        + quote(item["schema"], safe="")
                    ),
                }
                for item in schemas
            ],
        })

    @mcp.resource(
        "database://schemas/{schema}",
        name="schema_overview",
        description=(
            "Retrieve accessible objects and foreign key "
            "relationships for a database schema."
        ),
        mime_type="application/json",
    )
    def schema_overview(
        schema: str,
    ) -> str:
        settings = Settings()

        with create_pool(settings) as pool:
            pool.wait(timeout=settings.db_connect_timeout)
            result = get_schema_overview(
                pool=pool,
                schema=unquote(schema),
            )

        schema_path = quote(result["schema"], safe="")

        for item in result["objects"]:
            if item["object_type"] == "table":
                table_path = quote(item["name"], safe="")

                item["uri"] = (
                    f"database://schemas/{schema_path}"
                    f"/tables/{table_path}"
                )

        return json.dumps(result)
