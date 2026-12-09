import argparse
import asyncio
import json
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def smoke_test(base_compose: str) -> None:
    server = StdioServerParameters(
        command="docker",
        args=[
            "compose",
            "-f",
            base_compose,
            "-f",
            "compose.mcp.yml",
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "mcp",
        ],
        env=os.environ.copy(),
        cwd=os.getcwd(),
    )

    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            print("[PASS] MCP initialization")

            tools = await session.list_tools()

            assert len(tools.tools) == 28
            print("[PASS] All 28 MCP tools registered")

            status = await session.call_tool("server_status", {})
            assert not status.isError
            print("[PASS] Server status")

            connection = await session.call_tool(
                "test_connection",
                {},
            )

            assert not connection.isError

            payload = connection.structuredContent

            if payload is None:
                payload = json.loads(connection.content[0].text)

            assert payload["status"] == "connected"
            assert payload["username"] == "mcp_reader"
            assert payload["read_only"] == "on"

            print("[PASS] PostgreSQL read-only connection")

            schemas = await session.call_tool("list_schemas", {})
            assert not schemas.isError
            print("[PASS] Schema discovery")

            query = await session.call_tool(
                "execute_query",
                {"query": "SELECT 1 AS health_check"},
            )

            assert not query.isError
            print("[PASS] SQL query execution")

            blocked = await session.call_tool(
                "execute_query",
                {"query": "DELETE FROM public.customers WHERE FALSE"},
            )

            assert blocked.isError
            print("[PASS] Prohibited SQL rejected")

            resources = await session.list_resources()
            assert len(resources.resources) == 5
            print("[PASS] All 5 MCP resources registered")

            templates = await session.list_resource_templates()
            assert len(templates.resourceTemplates) == 2
            print("[PASS] Both resource templates registered")

            prompts = await session.list_prompts()
            assert len(prompts.prompts) == 10
            print("[PASS] All 10 MCP prompts registered")

    print("\nDocker smoke test completed successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Test the containerized MCP server.")

    parser.add_argument(
        "--compose-file",
        required=True,
        help="Path to the base Docker Compose configuration.",
    )

    args = parser.parse_args()

    asyncio.run(
        asyncio.wait_for(
            smoke_test(args.compose_file),
            timeout=120,
        )
    )


if __name__ == "__main__":
    main()
