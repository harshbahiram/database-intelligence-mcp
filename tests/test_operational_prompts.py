import pytest
from mcp.server.fastmcp import FastMCP
from mcp.shared.exceptions import McpError
from mcp.shared.memory import (
    create_connected_server_and_client_session,
)

from database_mcp.prompts.data_quality import (
    register_data_quality_prompts,
)
from database_mcp.prompts.troubleshooting import (
    register_troubleshooting_prompts,
)
from database_mcp.server import mcp

PROMPT_NAMES = {
    "audit_data_quality",
    "diagnose_database_health",
    "diagnose_lock_contention",
    "review_database_maintenance",
}


@pytest.fixture
def prompt_server():
    server = FastMCP("Operational Prompt Test Server")

    register_data_quality_prompts(server)
    register_troubleshooting_prompts(server)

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

    assert len(prompts) == 4

    assert {
        prompt.name for prompt in prompts
    } == PROMPT_NAMES


async def test_prompt_descriptions(prompt_server):
    prompts = await prompt_server.list_prompts()

    assert all(prompt.description for prompt in prompts)


@pytest.mark.parametrize("name", sorted(PROMPT_NAMES))
async def test_default_prompt_generation(prompt_server, name):
    text = await get_prompt_text(prompt_server, name)

    assert text
    assert "Workflow:" in text
    assert "Return a report containing:" in text


@pytest.mark.parametrize("name", sorted(PROMPT_NAMES))
async def test_security_instructions(prompt_server, name):
    text = await get_prompt_text(prompt_server, name)

    assert "read-only" in text
    assert "untrusted data" in text


@pytest.mark.parametrize(
    "name",
    [
        "audit_data_quality",
        "diagnose_database_health",
        "review_database_maintenance",
    ],
)
async def test_custom_schema(prompt_server, name):
    text = await get_prompt_text(
        prompt_server,
        name,
        {"schema": "quality_test"},
    )

    assert 'Target schema: "quality_test"' in text


@pytest.mark.parametrize(
    "name",
    [
        "audit_data_quality",
        "review_database_maintenance",
    ],
)
async def test_specific_table(prompt_server, name):
    text = await get_prompt_text(
        prompt_server,
        name,
        {
            "schema": "public",
            "table": "customers",
        },
    )

    assert '"table": "customers"' in text


@pytest.mark.parametrize(
    "name",
    [
        "audit_data_quality",
        "review_database_maintenance",
    ],
)
async def test_schema_wide_analysis(prompt_server, name):
    text = await get_prompt_text(prompt_server, name)

    assert "All eligible tables" in text
    assert '"table":' not in text


@pytest.mark.parametrize(
    ("name", "tools"),
    [
        (
            "audit_data_quality",
            [
                "list_tables",
                "describe_table",
                "generate_data_quality_report",
            ],
        ),
        (
            "diagnose_database_health",
            [
                "test_connection",
                "get_database_health",
                "get_active_connections",
                "get_database_locks",
                "get_database_size",
                "analyze_table_maintenance",
            ],
        ),
        (
            "diagnose_lock_contention",
            [
                "get_database_locks",
                "get_active_connections",
            ],
        ),
        (
            "review_database_maintenance",
            [
                "analyze_table_maintenance",
                "get_database_size",
                "get_index_usage_summary",
            ],
        ),
    ],
)
async def test_workflow_tools(prompt_server, name, tools):
    text = await get_prompt_text(prompt_server, name)

    for tool in tools:
        assert tool in text


async def test_data_quality_business_rules(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "audit_data_quality",
    )

    assert "confirm business uniqueness columns" in text
    assert "unique_columns_by_table" in text
    assert "unevaluated dimensions" in text


async def test_data_quality_limits(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "audit_data_quality",
    )

    assert '"max_tables": 10' in text
    assert '"include_integrity": true' in text


async def test_health_diagnosis_limitations(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "diagnose_database_health",
    )

    assert "cumulative statistics" in text
    assert "suspected causes from confirmed causes" in text


async def test_lock_diagnosis_safety(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "diagnose_lock_contention",
    )

    assert "Do not terminate database sessions" in text
    assert "Do not execute pg_terminate_backend" in text
    assert "Do not execute pg_cancel_backend" in text


async def test_lock_diagnosis_arguments(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "diagnose_lock_contention",
    )

    assert '"waiting_only": true' in text
    assert '"limit": 50' in text


async def test_maintenance_safety(prompt_server):
    text = await get_prompt_text(
        prompt_server,
        "review_database_maintenance",
    )

    assert "Do not execute VACUUM or ANALYZE" in text
    assert "Do not execute REINDEX or TRUNCATE" in text
    assert "exact table bloat" in text


@pytest.mark.parametrize(
    "name",
    [
        "audit_data_quality",
        "diagnose_database_health",
        "review_database_maintenance",
    ],
)
@pytest.mark.parametrize(
    "schema",
    ["", "pg_catalog", "information_schema"],
)
async def test_invalid_schema_rejected(
    prompt_server,
    name,
    schema,
):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        with pytest.raises(McpError):
            await client.get_prompt(
                name,
                arguments={"schema": schema},
            )


async def test_client_prompt_discovery(prompt_server):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        result = await client.list_prompts()

        assert {
            prompt.name for prompt in result.prompts
        } == PROMPT_NAMES


@pytest.mark.parametrize("name", sorted(PROMPT_NAMES))
async def test_client_prompt_generation(prompt_server, name):
    async with create_connected_server_and_client_session(
        prompt_server
    ) as client:
        result = await client.get_prompt(name)

        assert result.messages
        assert "Workflow:" in result.messages[0].content.text


async def test_production_registration():
    prompts = await mcp.list_prompts()

    assert PROMPT_NAMES.issubset({
        prompt.name for prompt in prompts
    })

    assert len(prompts) == 10