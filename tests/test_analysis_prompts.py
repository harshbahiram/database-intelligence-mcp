import pytest
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import (
    create_connected_server_and_client_session,
)

from database_mcp.prompts.analysis import register_analysis_prompts
from database_mcp.server import mcp


@pytest.fixture
def prompt_server():
    server = FastMCP("Prompt Test Server")
    register_analysis_prompts(server)

    return server


async def get_prompt_text(
    server,
    name,
    arguments=None,
):
    result = await server.get_prompt(
        name,
        arguments=arguments,
    )

    assert result.messages

    return result.messages[0].content.text


async def test_prompt_registration(prompt_server):
    prompts = await prompt_server.list_prompts()

    assert len(prompts) == 3


async def test_prompt_names(prompt_server):
    prompts = await prompt_server.list_prompts()

    assert {prompt.name for prompt in prompts} == {
        "explore_database",
        "analyze_table",
        "audit_database",
    }


async def test_prompt_descriptions(prompt_server):
    prompts = await prompt_server.list_prompts()

    assert all(
        prompt.description
        for prompt in prompts
    )


async def test_explore_database_default(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "explore_database",
    )

    assert 'Target schema: "public"' in text


async def test_explore_custom_schema(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "explore_database",
        {"schema": "quality_test"},
    )

    assert "database://schemas/quality_test" in text


async def test_explore_database_resources(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "explore_database",
    )

    assert "database://overview" in text
    assert "database://schemas" in text
    assert "database://schemas/public" in text


async def test_explore_database_tools(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "explore_database",
    )

    assert "list_tables" in text
    assert "get_relationships" in text
    assert "generate_er_diagram" in text


async def test_analyze_table(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "analyze_table",
        {"table": "customers"},
    )

    assert 'Target table: "customers"' in text
    assert "database://schemas/public/tables/customers" in text


async def test_analyze_custom_schema(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "analyze_table",
        {
            "schema": "performance_test",
            "table": "events",
        },
    )

    assert (
        "database://schemas/performance_test/tables/events"
        in text
    )


async def test_table_analysis_tools(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "analyze_table",
        {"table": "orders"},
    )

    assert "describe_table" in text
    assert "get_table_statistics" in text
    assert "analyze_indexes" in text
    assert "analyze_table_maintenance" in text


async def test_table_argument_required(prompt_server):
    prompts = await prompt_server.list_prompts()

    prompt = next(
        item
        for item in prompts
        if item.name == "analyze_table"
    )

    argument = next(
        item
        for item in prompt.arguments
        if item.name == "table"
    )

    assert argument.required is True


async def test_schema_argument_optional(prompt_server):
    prompts = await prompt_server.list_prompts()

    prompt = next(
        item
        for item in prompts
        if item.name == "explore_database"
    )

    argument = next(
        item
        for item in prompt.arguments
        if item.name == "schema"
    )

    assert argument.required is False


async def test_audit_default(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "audit_database",
    )

    assert "generate_audit_report" in text
    assert '"data_quality"' not in text


async def test_audit_with_data_quality(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "audit_database",
        {"include_data_quality": "true"},
    )

    assert '"data_quality"' in text


async def test_audit_without_data_quality(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "audit_database",
        {"include_data_quality": "false"},
    )

    assert '"data_quality"' not in text


async def test_audit_custom_schema(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "audit_database",
        {"schema": "quality_test"},
    )

    assert '"schema": "quality_test"' in text


async def test_audit_output_limits(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "audit_database",
    )

    assert '"max_tables": 10' in text
    assert '"limit": 20' in text


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("explore_database", {}),
        ("analyze_table", {"table": "customers"}),
        ("audit_database", {}),
    ],
)
async def test_read_only_instructions(
    prompt_server,
    name,
    arguments,
):
    text = await get_prompt_text(
        prompt_server,
        name,
        arguments,
    )

    assert "read-only" in text
    assert "untrusted data" in text


async def test_encoded_table_uri(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "analyze_table",
        {"table": "customer orders"},
    )

    assert "customer%20orders" in text


async def test_encoded_schema_uri(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "explore_database",
        {"schema": "sales reports"},
    )

    assert "sales%20reports" in text


async def test_audit_security_instructions(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "audit_database",
    )

    assert "Do not execute recommended DDL" in text
    assert "Do not terminate database sessions" in text


async def test_production_prompt_registration():
    prompts = await mcp.list_prompts()

    assert {
        "explore_database",
        "analyze_table",
        "audit_database",
    }.issubset({
        prompt.name for prompt in prompts
    })


async def test_client_prompt_discovery(prompt_server):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        result = await client.list_prompts()

        assert len(result.prompts) == 3


async def test_client_get_prompt(prompt_server):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        result = await client.get_prompt(
            "analyze_table",
            arguments={"table": "customers"},
        )

        assert result.messages
        assert "customers" in result.messages[0].content.text


async def test_invalid_quality_argument(prompt_server):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        from mcp.shared.exceptions import McpError

        with pytest.raises(McpError):
            await client.get_prompt(
                "audit_database",
                arguments={"include_data_quality": "invalid"},
            )


async def test_system_schema_rejected(prompt_server):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        from mcp.shared.exceptions import McpError

        with pytest.raises(McpError):
            await client.get_prompt(
                "explore_database",
                arguments={"schema": "pg_catalog"},
            )


async def test_empty_table_rejected(prompt_server):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        from mcp.shared.exceptions import McpError

        with pytest.raises(McpError):
            await client.get_prompt(
                "analyze_table",
                arguments={"table": ""},
            )