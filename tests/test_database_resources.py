import json

from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import AnyUrl

from database_mcp.server import mcp


async def test_database_resource_registered():
    resources = await mcp.list_resources()

    uris = {
        str(resource.uri)
        for resource in resources
    }
    print(uris)
    assert "database://overview" in uris


async def test_database_resource_metadata():
    resources = await mcp.list_resources()

    resource = next(
        item
        for item in resources
        if str(item.uri) == "database://overview"
    )

    assert resource.name == "database_overview"
    assert resource.mimeType == "application/json"
    assert resource.description


async def test_read_database_overview():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.read_resource(
            AnyUrl("database://overview")
        )

        assert len(result.contents) == 1

        content = result.contents[0]

        assert content.mimeType == "application/json"

        overview = json.loads(content.text)

        assert overview["engine"] == "PostgreSQL"
        assert overview["read_only"] is True
        assert overview["summary"]["table_count"] >= 4


async def test_overview_contains_public_schema():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.read_resource(
            AnyUrl("database://overview")
        )

        overview = json.loads(
            result.contents[0].text
        )

        assert any(
            item["schema"] == "public"
            for item in overview["schemas"]
        )


async def test_resource_discovery_through_client():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.list_resources()

        uris = {
            str(resource.uri)
            for resource in result.resources
        }

        assert {
            "database://server/info",
            "database://server/capabilities",
            "database://server/security",
            "database://overview",
        }.issubset(uris)


async def test_resource_read_does_not_modify_database():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        first = await client.read_resource(
            AnyUrl("database://overview")
        )

        second = await client.read_resource(
            AnyUrl("database://overview")
        )

        first_data = json.loads(
            first.contents[0].text
        )

        second_data = json.loads(
            second.contents[0].text
        )

        assert first_data["summary"] == second_data["summary"]
        assert first_data["read_only"] is True
        assert second_data["read_only"] is True