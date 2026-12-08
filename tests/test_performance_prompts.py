import json

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.shared.exceptions import McpError
from mcp.shared.memory import (
    create_connected_server_and_client_session,
)

from database_mcp.prompts.performance import (
    register_performance_prompts,
)
from database_mcp.server import mcp

SAMPLE_QUERY = "SELECT * FROM public.customers"

PROMPT_NAMES = {
    "optimize_query",
    "review_indexes",
    "analyze_execution_plan",
}


@pytest.fixture
def prompt_server():
    server = FastMCP("Performance Prompt Test Server")
    register_performance_prompts(server)

    return server


async def get_prompt_text(server, name, arguments=None):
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

    assert {prompt.name for prompt in prompts} == PROMPT_NAMES


async def test_prompt_descriptions(prompt_server):
    prompts = await prompt_server.list_prompts()

    assert all(prompt.description for prompt in prompts)


async def test_optimize_query(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "optimize_query",
        {"query": SAMPLE_QUERY},
    )

    assert SAMPLE_QUERY in text
    assert 'Target schema: "public"' in text


async def test_optimize_custom_schema(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "optimize_query",
        {
            "query": "SELECT * FROM performance_test.events",
            "schema": "performance_test",
        },
    )

    assert 'Target schema: "performance_test"' in text


async def test_query_validation_workflow(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "optimize_query",
        {"query": SAMPLE_QUERY},
    )

    assert "validate_query" in text
    assert "Stop if validation fails" in text


async def test_optimization_tools(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "optimize_query",
        {"query": SAMPLE_QUERY},
    )

    for tool in [
        "explain_query",
        "describe_table",
        "analyze_indexes",
        "get_table_statistics",
    ]:
        assert tool in text


async def test_query_rewrite_validation(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "optimize_query",
        {"query": SAMPLE_QUERY},
    )

    assert "preserving semantics" in text
    assert "Validate and explain" in text


async def test_query_cost_comparison(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "optimize_query",
        {"query": SAMPLE_QUERY},
    )

    assert "Estimated cost comparison" in text


async def test_review_indexes_default(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "review_indexes",
    )

    assert 'Target schema: "public"' in text


async def test_review_indexes_custom_schema(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "review_indexes",
        {"schema": "performance_test"},
    )

    assert '"schema": "performance_test"' in text


async def test_index_review_tools(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "review_indexes",
    )

    for tool in [
        "analyze_indexes",
        "get_index_usage_summary",
        "detect_missing_foreign_key_indexes",
        "recommend_indexes",
    ]:
        assert tool in text


async def test_unused_index_warning(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "review_indexes",
    )

    assert "Zero recorded scans" in text
    assert "statistics reset time" in text


async def test_constraint_index_protection(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "review_indexes",
    )

    assert "constraint-backed indexes" in text


async def test_index_modification_prohibited(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "review_indexes",
    )

    assert "Do not execute CREATE INDEX or DROP INDEX" in text


async def test_execution_plan_prompt(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "analyze_execution_plan",
        {"query": SAMPLE_QUERY},
    )

    assert SAMPLE_QUERY in text
    assert "validate_query" in text
    assert "explain_query" in text


async def test_execution_plan_operations(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "analyze_execution_plan",
        {"query": SAMPLE_QUERY},
    )

    assert "sequential scans" in text
    assert "index scans" in text
    assert "highest-cost plan subtree" in text


async def test_execution_cost_limitation(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "analyze_execution_plan",
        {"query": SAMPLE_QUERY},
    )

    assert "Estimated costs are not execution times" in text


async def test_sequential_scan_warning(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "analyze_execution_plan",
        {"query": SAMPLE_QUERY},
    )

    assert "Sequential scans are not inherently inefficient" in text


@pytest.mark.parametrize(
    "name",
    ["optimize_query", "analyze_execution_plan"],
)
async def test_explain_analyze_prohibited(prompt_server, name):
    text = await get_prompt_text(
        prompt_server,
        name,
        {"query": SAMPLE_QUERY},
    )

    assert "Do not execute EXPLAIN ANALYZE" in text


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("optimize_query", {"query": SAMPLE_QUERY}),
        ("review_indexes", {}),
        ("analyze_execution_plan", {"query": SAMPLE_QUERY}),
    ],
)
async def test_security_instructions(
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


async def test_query_json_encoding(prompt_server):
    query = 'SELECT "name" FROM customers\nWHERE id = 1'

    text = await get_prompt_text(
        prompt_server,
        "optimize_query",
        {"query": query},
    )

    assert json.dumps(query) in text


@pytest.mark.parametrize(
    "name",
    ["optimize_query", "analyze_execution_plan"],
)
async def test_query_argument_required(prompt_server, name):
    prompts = await prompt_server.list_prompts()

    prompt = next(
        item for item in prompts if item.name == name
    )

    argument = next(
        item
        for item in prompt.arguments
        if item.name == "query"
    )

    assert argument.required is True


async def test_production_registration():
    prompts = await mcp.list_prompts()

    assert PROMPT_NAMES.issubset({
        prompt.name for prompt in prompts
    })


async def test_client_prompt_discovery(prompt_server):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        result = await client.list_prompts()

        assert {
            prompt.name for prompt in result.prompts
        } == PROMPT_NAMES


async def test_client_get_prompt(prompt_server):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        result = await client.get_prompt(
            "optimize_query",
            arguments={"query": SAMPLE_QUERY},
        )

        assert SAMPLE_QUERY in result.messages[0].content.text


@pytest.mark.parametrize(
    "name",
    ["optimize_query", "analyze_execution_plan"],
)
@pytest.mark.parametrize("query", ["", " "])
async def test_empty_query_rejected(
    prompt_server,
    name,
    query,
):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        with pytest.raises(McpError):
            await client.get_prompt(
                name,
                arguments={"query": query},
            )


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        (
            "optimize_query",
            {"query": SAMPLE_QUERY, "schema": "pg_catalog"},
        ),
        (
            "review_indexes",
            {"schema": "information_schema"},
        ),
    ],
)
async def test_system_schema_rejected(
    prompt_server,
    name,
    arguments,
):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        with pytest.raises(McpError):
            await client.get_prompt(
                name,
                arguments=arguments,
            )