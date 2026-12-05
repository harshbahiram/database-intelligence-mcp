from database_mcp.server import mcp, server_status


def test_server_status() -> None:
    assert server_status() == {"status": "running", "message": "Database Intelligence MCP is operational."}


async def test_tool_registration() -> None:
    tools = await mcp.list_tools()

    assert any(tool.name == "server_status" for tool in tools)