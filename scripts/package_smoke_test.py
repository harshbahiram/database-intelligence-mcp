import argparse
import asyncio
import json
import os
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from database_mcp.config import Settings


def get_result(result):
    if result.structuredContent is not None:
        return result.structuredContent

    return json.loads(result.content[0].text)


async def smoke_test(executable: Path) -> None:
    settings = Settings()

    env = {
        **os.environ,
        "APP_ENV": settings.app_env,
        "DB_HOST": settings.db_host,
        "DB_PORT": str(settings.db_port),
        "DB_NAME": settings.db_name,
        "DB_USER": settings.db_user,
        "DB_PASSWORD": settings.db_password.get_secret_value(),
        "DB_SSLMODE": settings.db_sslmode,
    }

    params = StdioServerParameters(
        command=str(executable),
        env=env,
        cwd=str(executable.parent),
    )

    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            print("[PASS] MCP initialization")

            tools = await session.list_tools()
            assert len(tools.tools) == 28
            print("[PASS] 28 registered tools")

            status = await session.call_tool("server_status", {})
            assert not status.isError
            assert get_result(status)["status"] == "running"
            print("[PASS] Server status")

            connection = await session.call_tool("test_connection", {})
            assert not connection.isError

            data = get_result(connection)

            assert data["status"] == "connected"
            assert data["username"] == settings.db_user
            assert data["read_only"] == "on"
            print("[PASS] PostgreSQL read-only connection")

            schemas = await session.call_tool("list_schemas", {})
            assert not schemas.isError
            print("[PASS] Schema discovery")

            query = await session.call_tool(
                "execute_query",
                {"query": "SELECT 1 AS value"},
            )
            assert not query.isError
            assert get_result(query)["row_count"] == 1
            print("[PASS] SQL execution")

            blocked = await session.call_tool(
                "execute_query",
                {"query": ("DELETE FROM public.customers WHERE FALSE")},
            )
            assert blocked.isError
            print("[PASS] Unsafe SQL rejected")

            resources = await session.list_resources()
            assert len(resources.resources) == 5
            print("[PASS] 5 registered resources")

            templates = await session.list_resource_templates()
            assert len(templates.resourceTemplates) == 2
            print("[PASS] 2 resource templates")

            prompts = await session.list_prompts()
            assert len(prompts.prompts) == 10
            print("[PASS] 10 registered prompts")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--executable",
        type=Path,
        required=True,
    )
    args = parser.parse_args()

    executable = args.executable.resolve()

    if not executable.is_file():
        parser.error("Installed MCP executable was not found.")

    asyncio.run(
        asyncio.wait_for(
            smoke_test(executable),
            timeout=120,
        )
    )

    print("\nAll package smoke tests passed.")


if __name__ == "__main__":
    main()
