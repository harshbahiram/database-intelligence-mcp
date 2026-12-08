from database_mcp.server import mcp, server_status


def test_server_status() -> None:
    assert server_status() == {
        "status": "running",
        "message": "Database Intelligence MCP is operational.",
    }


async def test_tool_registration() -> None:
    tools = await mcp.list_tools()
    names = {tool.name for tool in tools}

    assert {
        "server_status",
        "test_connection",
        "list_schemas",
        "list_tables",
        "describe_table",
        "get_relationships",
        "get_table_statistics",
        "preview_table",
        "validate_query",
        "execute_query",
        "explain_query",
        "analyze_indexes",
        "get_index_usage_summary",
        "detect_missing_foreign_key_indexes",
        "recommend_indexes",
        "detect_duplicates",
        "detect_null_values",
        "detect_orphan_records",
        "profile_column",
        "score_table_quality",
        "generate_data_quality_report",
        "get_database_health",
        "get_database_size",
        "get_active_connections",
        "analyze_table_maintenance",
        "get_database_locks",
        "generate_er_diagram",
        "generate_audit_report",
    } <= names
