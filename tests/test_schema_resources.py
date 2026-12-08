import json

import pytest
from mcp.shared.memory import (
    create_connected_server_and_client_session,
)
from pydantic import AnyUrl

from database_mcp.server import mcp


async def test_schema_resource_registered():
    resources = await mcp.list_resources()

    assert "database://schemas" in {
        str(resource.uri)
        for resource in resources
    }


async def test_schema_template_registered():
    templates = await mcp.list_resource_templates()

    assert "database://schemas/{schema}" in {
        str(template.uriTemplate)
        for template in templates
    }


async def test_template_metadata():
    templates = await mcp.list_resource_templates()

    template = next(
        item
        for item in templates
        if str(item.uriTemplate)
        == "database://schemas/{schema}"
    )

    assert template.name == "schema_overview"
    assert template.mimeType == "application/json"
    assert template.description


async def test_schema_discovery_resource():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.read_resource(
            AnyUrl("database://schemas")
        )

        data = json.loads(result.contents[0].text)

        assert data["total_schemas"] == len(
            data["schemas"]
        )

        assert any(
            item["schema"] == "public"
            for item in data["schemas"]
        )


async def test_discovered_resource_uris():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.read_resource(
            AnyUrl("database://schemas")
        )

        data = json.loads(result.contents[0].text)

        public = next(
            item
            for item in data["schemas"]
            if item["schema"] == "public"
        )

        assert public["uri"] == "database://schemas/public"


async def test_public_schema_resource():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.read_resource(
            AnyUrl("database://schemas/public")
        )

        data = json.loads(result.contents[0].text)

        assert data["schema"] == "public"
        assert data["summary"]["tables"] == 4
        assert data["summary"]["foreign_keys"] == 3


@pytest.mark.parametrize(
    "schema",
    [
        "schema_test",
        "quality_test",
        "performance_test",
    ],
)
async def test_dynamic_schema_resource(schema):
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.read_resource(
            AnyUrl(f"database://schemas/{schema}")
        )

        data = json.loads(result.contents[0].text)

        assert data["schema"] == schema
        assert data["summary"]["total_objects"] > 0


async def test_restricted_schema_resource():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.read_resource(
            AnyUrl("database://schemas/security_test")
        )

        data = json.loads(result.contents[0].text)

        assert data["summary"]["total_objects"] == 0


async def test_template_discovery_through_client():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.list_resource_templates()

        assert "database://schemas/{schema}" in {
            str(template.uriTemplate)
            for template in result.resourceTemplates
        }


async def test_follow_discovered_resource():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        discovery = await client.read_resource(
            AnyUrl("database://schemas")
        )

        data = json.loads(discovery.contents[0].text)

        public = next(
            item
            for item in data["schemas"]
            if item["schema"] == "public"
        )

        result = await client.read_resource(
            AnyUrl(public["uri"])
        )

        overview = json.loads(result.contents[0].text)

        assert overview["schema"] == "public"