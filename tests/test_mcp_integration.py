import json
from contextlib import asynccontextmanager

import pytest
from mcp.shared.memory import (
    create_connected_server_and_client_session,
)
from pydantic import AnyUrl

from database_mcp.server import mcp


@pytest.fixture
def client(fixture_target):
    @asynccontextmanager
    async def connect():
        async with create_connected_server_and_client_session(mcp) as session:
            yield session

    return connect


TOOL_CASES = [
    # Server tools
    ("server_status", {}),
    ("test_connection", {}),
    # Schema intelligence
    ("list_schemas", {}),
    ("list_tables", {"schema": "public"}),
    (
        "describe_table",
        {"schema": "public", "table": "customers"},
    ),
    ("get_relationships", {"schema": "public"}),
    (
        "get_table_statistics",
        {"schema": "public", "table": "customers"},
    ),
    # Query intelligence
    (
        "preview_table",
        {"schema": "public", "table": "customers", "limit": 2},
    ),
    ("validate_query", {"query": "SELECT 1"}),
    ("execute_query", {"query": "SELECT 1 AS value"}),
    # Performance intelligence
    (
        "explain_query",
        {"query": "SELECT * FROM public.customers"},
    ),
    ("analyze_indexes", {"schema": "public"}),
    ("get_index_usage_summary", {"schema": "public"}),
    (
        "detect_missing_foreign_key_indexes",
        {"schema": "public"},
    ),
    ("recommend_indexes", {"schema": "public"}),
    # Data quality intelligence
    (
        "detect_duplicates",
        {
            "schema": "public",
            "table": "customers",
            "columns": ["name"],
        },
    ),
    (
        "detect_null_values",
        {"schema": "public", "table": "customers"},
    ),
    (
        "detect_orphan_records",
        {
            "source_schema": "public",
            "source_table": "orders",
            "source_columns": ["customer_id"],
            "target_schema": "public",
            "target_table": "customers",
            "target_columns": ["id"],
        },
    ),
    (
        "profile_column",
        {
            "schema": "public",
            "table": "customers",
            "column": "name",
        },
    ),
    (
        "score_table_quality",
        {"schema": "public", "table": "customers"},
    ),
    (
        "generate_data_quality_report",
        {
            "schema": "public",
            "table": "customers",
        },
    ),
    # Operational intelligence
    ("get_database_health", {}),
    ("get_database_size", {"schema": "public"}),
    ("get_active_connections", {"limit": 5}),
    (
        "analyze_table_maintenance",
        {"schema": "public", "table": "customers"},
    ),
    ("get_database_locks", {"limit": 5}),
    # Visualization
    (
        "generate_er_diagram",
        {"schema": "public"},
    ),
    # Comprehensive auditing
    (
        "generate_audit_report",
        {
            "schema": "public",
            "sections": ["schema", "health"],
        },
    ),
]


@pytest.mark.parametrize(
    ("name", "arguments"),
    TOOL_CASES,
    ids=[case[0] for case in TOOL_CASES],
)
async def test_tool_execution(client, name, arguments):
    async with client() as session:
        result = await session.call_tool(
            name,
            arguments=arguments,
        )

        assert not result.isError, result.content
        assert result.content or result.structuredContent


async def test_all_registered_tools_are_tested(client):
    async with client() as session:
        result = await session.list_tools()

        registered = {tool.name for tool in result.tools}
        tested = {name for name, _ in TOOL_CASES}

        assert registered == tested
        assert len(tested) == 28


def get_result_data(result):
    assert not result.isError, result.content

    if result.structuredContent is not None:
        return result.structuredContent

    return json.loads(result.content[0].text)


async def test_server_status_response(client):
    async with client() as session:
        result = await session.call_tool("server_status", {})

        data = get_result_data(result)

        assert data["status"] == "running"


async def test_duplicate_labels_then_unique_aliases(client):
    async with client() as session:
        rejected = await session.call_tool(
            "execute_query", {"query": "SELECT 1 AS private_label, 2 AS private_label"}
        )
        assert rejected.isError
        assert "unique aliases" in rejected.content[0].text
        assert "private_label" not in rejected.content[0].text
        success = await session.call_tool(
            "execute_query", {"query": "SELECT 1 AS first_value, 2 AS second_value"}
        )
        data = get_result_data(success)
        assert data["columns"] == ["first_value", "second_value"]
        assert data["rows"] == [{"first_value": 1, "second_value": 2}]


@pytest.mark.parametrize("tool", ["generate_audit_report", "generate_data_quality_report"])
async def test_audit_scope_through_protocol(client, tool):
    async with client() as session:
        for schema in ("audit_private", "audit_missing"):
            result = await session.call_tool(tool, {"schema": schema})
            assert result.isError
            assert "Schema not found or inaccessible" in result.content[0].text
            assert schema not in result.content[0].text
        args = {"sections": ["data_quality"]} if tool == "generate_audit_report" else {}
        empty = await session.call_tool(tool, {"schema": "audit_empty", **args})
        assert get_result_data(empty)["status"] == (
            "not_evaluated" if tool == "generate_audit_report" else "no_tables"
        )
        for schema, status in [("public", "partial"), ("quality_test", "failed")]:
            result = await session.call_tool(
                tool,
                {
                    "schema": schema,
                    "unique_columns_by_table": {"customers": ["unknown_column"]},
                    **args,
                },
            )
            if tool == "generate_audit_report":
                assert result.isError
            else:
                assert get_result_data(result)["status"] == status
        valid = await session.call_tool(tool, {"schema": "public", **args})
        assert get_result_data(valid)["status"] == "completed"


async def test_connection_response(client):
    async with client() as session:
        result = await session.call_tool("test_connection", {})

        data = get_result_data(result)

        assert data["status"] == "connected"
        assert data["read_only"] == "on"
        assert data["username"] == "mcp_reader"


async def test_query_result(client):
    async with client() as session:
        result = await session.call_tool(
            "execute_query",
            {"query": "SELECT 42 AS value"},
        )

        data = get_result_data(result)

        assert data["columns"] == ["value"]
        assert data["rows"] == [{"value": 42}]
        assert data["row_count"] == 1
        assert data["truncated"] is False


async def test_query_result_limit(client):
    async with client() as session:
        result = await session.call_tool(
            "execute_query",
            {
                "query": "SELECT id FROM public.customers",
                "limit": 2,
            },
        )

        data = get_result_data(result)

        assert data["row_count"] == 2
        assert data["limit"] == 2
        assert data["truncated"] is True


async def test_preview_result(client):
    async with client() as session:
        result = await session.call_tool(
            "preview_table",
            {
                "schema": "public",
                "table": "customers",
                "limit": 2,
            },
        )

        data = get_result_data(result)

        assert data["schema"] == "public"
        assert data["table"] == "customers"
        assert data["row_count"] == 2
        assert "id" in data["columns"]


async def test_invalid_sql_validation(client):
    async with client() as session:
        result = await session.call_tool(
            "validate_query",
            {"query": "DELETE FROM public.customers"},
        )

        data = get_result_data(result)

        assert data["valid"] is False


async def test_execution_plan_response(client):
    async with client() as session:
        result = await session.call_tool(
            "explain_query",
            {"query": "SELECT * FROM public.customers"},
        )

        data = get_result_data(result)

        assert data["analyzed"] is False
        assert "plan" in data
        assert "analysis" in data
        assert data["total_cost"] >= 0


async def test_er_diagram_response(client):
    async with client() as session:
        result = await session.call_tool(
            "generate_er_diagram",
            {"schema": "public"},
        )

        data = get_result_data(result)

        assert data["format"] == "mermaid"
        assert "erDiagram" in data["diagram"]
        assert data["relationship_count"] >= 1


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM public.customers",
        "DROP TABLE public.customers",
        "SELECT 1; SELECT 2",
        "SELECT pg_sleep(1)",
        "SELECT * FROM pg_catalog.pg_authid",
    ],
)
async def test_prohibited_query_execution(client, query):
    async with client() as session:
        result = await session.call_tool(
            "execute_query",
            {"query": query},
        )

        assert result.isError is True


async def test_sensitive_column_access(client):
    async with client() as session:
        result = await session.call_tool(
            "execute_query",
            {"query": ("SELECT password_hash FROM security_test.accounts")},
        )

        assert result.isError is True

        message = str(result.content)

        assert "Insufficient database permissions" in message
        assert "password_hash" not in message


async def test_sanitized_database_error(client):
    async with client() as session:
        result = await session.call_tool(
            "execute_query",
            {"query": "SELECT * FROM public.mcp_private_table"},
        )

        assert result.isError is True

        message = str(result.content)

        assert "does not exist or is inaccessible" in message
        assert "mcp_private_table" not in message


async def test_recovery_after_failed_request(client):
    async with client() as session:
        failed = await session.call_tool(
            "execute_query",
            {"query": "SELECT 1 / 0"},
        )

        assert failed.isError is True

        successful = await session.call_tool(
            "execute_query",
            {"query": "SELECT 100 AS value"},
        )

        data = get_result_data(successful)

        assert data["rows"] == [{"value": 100}]


async def test_missing_required_argument(client):
    async with client() as session:
        result = await session.call_tool(
            "execute_query",
            {},
        )

        assert result.isError is True


async def test_invalid_argument_type(client):
    async with client() as session:
        result = await session.call_tool(
            "preview_table",
            {
                "table": "customers",
                "limit": "invalid",
            },
        )

        assert result.isError is True


async def test_unknown_tool(client):
    async with client() as session:
        result = await session.call_tool(
            "nonexistent_tool",
            {},
        )

        assert result.isError is True


@pytest.mark.parametrize(
    "uri",
    [
        "database://server/info",
        "database://server/capabilities",
        "database://server/security",
        "database://overview",
        "database://schemas",
        "database://schemas/public",
        "database://schemas/public/tables/customers",
    ],
)
async def test_resource_execution(client, uri):
    async with client() as session:
        result = await session.read_resource(AnyUrl(uri))

        assert result.contents

        content = result.contents[0]

        assert content.mimeType == "application/json"
        assert isinstance(json.loads(content.text), dict)


PROMPT_CASES = [
    ("explore_database", {"schema": "public"}),
    ("analyze_table", {"table": "customers"}),
    ("audit_database", {}),
    ("optimize_query", {"query": "SELECT 1"}),
    ("review_indexes", {}),
    ("analyze_execution_plan", {"query": "SELECT 1"}),
    ("audit_data_quality", {}),
    ("diagnose_database_health", {}),
    ("diagnose_lock_contention", {}),
    ("review_database_maintenance", {}),
]


@pytest.mark.parametrize(
    ("name", "arguments"),
    PROMPT_CASES,
    ids=[case[0] for case in PROMPT_CASES],
)
async def test_prompt_execution(client, name, arguments):
    async with client() as session:
        result = await session.get_prompt(
            name,
            arguments=arguments,
        )

        assert result.messages
        assert result.messages[0].content.text.strip()


async def test_capability_discovery(client):
    async with client() as session:
        result = await session.read_resource(AnyUrl("database://server/capabilities"))

        data = json.loads(result.contents[0].text)

        assert data["tool_count"] == 28
        assert data["resource_count"] == 5
        assert data["resource_template_count"] == 2
        assert data["prompt_count"] == 10
        assert data["automatic_database_modification"] is False
