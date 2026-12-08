import json

import pytest
from mcp.shared.memory import (
    create_connected_server_and_client_session,
)
from pydantic import AnyUrl

from database_mcp.server import mcp

TABLE_TEMPLATE = (
    "database://schemas/{schema}/tables/{table}"
)


async def read_resource(client, uri):
    result = await client.read_resource(AnyUrl(uri))

    assert len(result.contents) == 1
    assert result.contents[0].mimeType == "application/json"

    return json.loads(result.contents[0].text)


async def test_table_template_registered():
    templates = await mcp.list_resource_templates()

    assert TABLE_TEMPLATE in {
        str(item.uriTemplate)
        for item in templates
    }


async def test_table_template_metadata():
    templates = await mcp.list_resource_templates()

    template = next(
        item
        for item in templates
        if str(item.uriTemplate) == TABLE_TEMPLATE
    )

    assert template.name == "table_overview"
    assert template.mimeType == "application/json"
    assert template.description


async def test_template_discovery():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await client.list_resource_templates()

        assert TABLE_TEMPLATE in {
            str(item.uriTemplate)
            for item in result.resourceTemplates
        }


@pytest.mark.parametrize(
    "table",
    ["customers", "orders", "products", "order_items"],
)
async def test_public_table_resources(table):
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await read_resource(
            client,
            f"database://schemas/public/tables/{table}",
        )

        assert result["schema"] == "public"
        assert result["table"] == table
        assert result["columns"]
        assert result["statistics"]


async def test_custom_schema_resource():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await read_resource(
            client,
            "database://schemas/performance_test/tables/events",
        )

        assert result["schema"] == "performance_test"
        assert result["table"] == "events"
        assert result["summary"]["index_count"] >= 7


async def test_table_resource_links():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        uri = "database://schemas/public/tables/customers"

        result = await read_resource(client, uri)

        assert result["links"]["self"] == uri
        assert result["links"]["schema"] == (
            "database://schemas/public"
        )
        assert result["links"]["database"] == (
            "database://overview"
        )


async def test_schema_contains_table_links():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await read_resource(
            client,
            "database://schemas/public",
        )

        for item in result["objects"]:
            if item["object_type"] == "table":
                assert item["uri"] == (
                    "database://schemas/public/tables/"
                    + item["name"]
                )


async def test_follow_table_resource_link():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        schema = await read_resource(
            client,
            "database://schemas/public",
        )

        customers = next(
            item
            for item in schema["objects"]
            if item["name"] == "customers"
        )

        table = await read_resource(
            client,
            customers["uri"],
        )

        assert table["table"] == "customers"


async def test_follow_parent_schema_link():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        table = await read_resource(
            client,
            "database://schemas/public/tables/orders",
        )

        schema = await read_resource(
            client,
            table["links"]["schema"],
        )

        assert schema["schema"] == "public"


async def test_resource_contains_no_raw_records():
    async with create_connected_server_and_client_session(
        mcp
    ) as client:
        result = await read_resource(
            client,
            "database://schemas/public/tables/customers",
        )

        assert "rows" not in result
        assert "samples" not in result
        assert "records" not in result