import json

from database_mcp.server import mcp

EXPECTED_RESOURCES = {
    "database://server/info",
    "database://server/capabilities",
    "database://server/security",
    "database://overview",
    "database://schemas",
}

EXPECTED_TEMPLATES = {
    "database://schemas/{schema}",
    "database://schemas/{schema}/tables/{table}",
}

EXPECTED_PROMPTS = {
    "explore_database",
    "analyze_table",
    "audit_database",
    "optimize_query",
    "review_indexes",
    "analyze_execution_plan",
    "audit_data_quality",
    "diagnose_database_health",
    "diagnose_lock_contention",
    "review_database_maintenance",
}


async def get_capabilities():
    contents = list(
        await mcp.read_resource(
            "database://server/capabilities"
        )
    )

    assert len(contents) == 1

    return json.loads(contents[0].content)


async def test_tool_count():
    tools = await mcp.list_tools()

    assert len(tools) == 28


async def test_resource_inventory():
    resources = await mcp.list_resources()

    assert {
        str(item.uri) for item in resources
    } == EXPECTED_RESOURCES


async def test_template_inventory():
    templates = await mcp.list_resource_templates()

    assert {
        str(item.uriTemplate) for item in templates
    } == EXPECTED_TEMPLATES


async def test_prompt_inventory():
    prompts = await mcp.list_prompts()

    assert {
        item.name for item in prompts
    } == EXPECTED_PROMPTS


async def test_capability_counts():
    result = await get_capabilities()

    assert result["tool_count"] == 28
    assert result["resource_count"] == 5
    assert result["resource_template_count"] == 2
    assert result["prompt_count"] == 10


async def test_capability_tool_discovery():
    result = await get_capabilities()
    tools = await mcp.list_tools()

    assert result["tools"] == sorted(
        item.name for item in tools
    )


async def test_capability_resource_discovery():
    result = await get_capabilities()

    assert set(result["resources"]) == EXPECTED_RESOURCES


async def test_capability_template_discovery():
    result = await get_capabilities()

    assert (
        set(result["resource_templates"])
        == EXPECTED_TEMPLATES
    )


async def test_capability_prompt_discovery():
    result = await get_capabilities()

    assert set(result["prompts"]) == EXPECTED_PROMPTS


async def test_capability_security():
    result = await get_capabilities()

    assert result["automatic_database_modification"] is False


async def test_unique_tool_names():
    tools = await mcp.list_tools()

    names = [item.name for item in tools]

    assert len(names) == len(set(names))


async def test_capability_count_consistency():
    result = await get_capabilities()

    assert result["tool_count"] == len(result["tools"])

    assert result["resource_count"] == len(
        result["resources"]
    )

    assert result["resource_template_count"] == len(
        result["resource_templates"]
    )

    assert result["prompt_count"] == len(
        result["prompts"]
    )