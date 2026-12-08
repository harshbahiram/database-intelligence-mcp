import json
from importlib.metadata import version

import pytest
from mcp.server.fastmcp import FastMCP

from database_mcp.resources.server import register_server_resources
from database_mcp.server import mcp


async def read_json_resource(server, uri):
    contents = list(await server.read_resource(uri))

    assert len(contents) == 1
    assert contents[0].mime_type == "application/json"

    return json.loads(contents[0].content)


@pytest.fixture
def resource_server():
    server = FastMCP("Resource Test Server")
    register_server_resources(server)

    return server


async def test_resource_registration(resource_server):
    resources = await resource_server.list_resources()

    assert len(resources) == 3


async def test_resource_uris(resource_server):
    resources = await resource_server.list_resources()

    uris = {str(resource.uri) for resource in resources}

    assert uris == {
        "database://server/info",
        "database://server/capabilities",
        "database://server/security",
    }


async def test_resource_mime_types(resource_server):
    resources = await resource_server.list_resources()

    assert all(
        resource.mimeType == "application/json"
        for resource in resources
    )


async def test_resource_descriptions(resource_server):
    resources = await resource_server.list_resources()

    assert all(
        resource.description
        for resource in resources
    )


async def test_server_information(resource_server):
    result = await read_json_resource(
        resource_server,
        "database://server/info",
    )

    assert result["name"] == "Database Intelligence MCP"
    assert result["protocol"] == "MCP"
    assert result["access_mode"] == "read_only"


async def test_server_version(resource_server):
    result = await read_json_resource(
        resource_server,
        "database://server/info",
    )

    assert result["version"] == version(
        "database-intelligence-mcp"
    )


async def test_supported_databases(resource_server):
    result = await read_json_resource(
        resource_server,
        "database://server/info",
    )

    assert result["supported_databases"] == ["PostgreSQL"]


async def test_server_capabilities(resource_server):
    result = await read_json_resource(
        resource_server,
        "database://server/capabilities",
    )

    assert "schema_intelligence" in result["capabilities"]
    assert "performance_intelligence" in result["capabilities"]
    assert "comprehensive_auditing" in result["capabilities"]


async def test_dynamic_tool_discovery(resource_server):
    @resource_server.tool()
    def example_tool() -> str:
        """Example test tool."""
        return "example"

    result = await read_json_resource(
        resource_server,
        "database://server/capabilities",
    )

    assert result["tool_count"] == 1
    assert result["tools"] == ["example_tool"]


async def test_automatic_modifications_disabled(resource_server):
    result = await read_json_resource(
        resource_server,
        "database://server/capabilities",
    )

    assert result["automatic_database_modification"] is False


async def test_security_resource(resource_server):
    result = await read_json_resource(
        resource_server,
        "database://server/security",
    )

    assert result["access_mode"] == "read_only"
    assert result["controls"]
    assert result["prohibited_operations"]
    assert result["limitations"]


async def test_security_limitations(resource_server):
    result = await read_json_resource(
        resource_server,
        "database://server/security",
    )

    assert (
        "SQL validation is defense in depth."
        in result["limitations"]
    )


async def test_no_credentials_exposed(
    resource_server,
    monkeypatch,
):
    monkeypatch.setenv(
        "DB_PASSWORD",
        "sensitive-test-password",
    )

    for uri in [
        "database://server/info",
        "database://server/capabilities",
        "database://server/security",
    ]:
        result = await read_json_resource(
            resource_server,
            uri,
        )

        assert "sensitive-test-password" not in json.dumps(result)


async def test_production_server_resources():
    resources = await mcp.list_resources()

    uris = {str(resource.uri) for resource in resources}

    assert {
        "database://server/info",
        "database://server/capabilities",
        "database://server/security",
    }.issubset(uris)


async def test_production_tool_count():
    result = await read_json_resource(
        mcp,
        "database://server/capabilities",
    )

    tools = await mcp.list_tools()

    assert result["tool_count"] == len(tools)
    assert result["tools"] == sorted(
        tool.name for tool in tools
    )


async def test_production_audit_capability():
    result = await read_json_resource(
        mcp,
        "database://server/capabilities",
    )

    assert "generate_audit_report" in result["tools"]