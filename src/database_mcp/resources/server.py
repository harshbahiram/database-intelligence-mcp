import json
from importlib.metadata import version

from mcp.server.fastmcp import FastMCP


def register_server_resources(mcp: FastMCP) -> None:
    """Register static server information resources."""

    @mcp.resource(
        "database://server/info",
        name="server_info",
        description="Database Intelligence MCP server information.",
        mime_type="application/json",
    )
    def server_info() -> str:
        return json.dumps(
            {
                "name": "Database Intelligence MCP",
                "version": version("database-intelligence-mcp"),
                "protocol": "MCP",
                "supported_databases": ["PostgreSQL"],
                "transport": "stdio",
                "access_mode": "read_only",
            }
        )

    @mcp.resource(
        "database://server/capabilities",
        name="server_capabilities",
        description="Discover supported MCP capabilities.",
        mime_type="application/json",
    )
    async def server_capabilities() -> str:
        tools = await mcp.list_tools()
        resources = await mcp.list_resources()
        templates = await mcp.list_resource_templates()
        prompts = await mcp.list_prompts()

        return json.dumps(
            {
                "capabilities": [
                    "schema_intelligence",
                    "secure_query_execution",
                    "performance_intelligence",
                    "data_quality_intelligence",
                    "operational_monitoring",
                    "database_visualization",
                    "comprehensive_auditing",
                    "resource_discovery",
                    "guided_analysis_workflows",
                ],
                "tool_count": len(tools),
                "resource_count": len(resources),
                "resource_template_count": len(templates),
                "prompt_count": len(prompts),
                "tools": sorted(item.name for item in tools),
                "resources": sorted(str(item.uri) for item in resources),
                "resource_templates": sorted(item.uriTemplate for item in templates),
                "prompts": sorted(item.name for item in prompts),
                "automatic_database_modification": False,
            }
        )

    @mcp.resource(
        "database://server/security",
        name="server_security",
        description="Database access policies and security limitations.",
        mime_type="application/json",
    )
    def server_security() -> str:
        return json.dumps(
            {
                "access_mode": "read_only",
                "controls": [
                    "Restricted database credentials",
                    "Read-only transactions",
                    "SQL validation",
                    "Function allowlisting",
                    "Parameterized metadata queries",
                    "Statement timeouts",
                    "Bounded query results",
                    "Permission-aware metadata discovery",
                ],
                "prohibited_operations": [
                    "Automatic database modifications",
                    "Automatic index creation or removal",
                    "Automatic maintenance commands",
                    "Automatic session termination",
                ],
                "limitations": [
                    "SQL validation is defense in depth.",
                    "Database privileges must be configured correctly.",
                    "Result limits do not bound total computation.",
                    "Monitoring visibility depends on permissions.",
                    "Recommendations require human review.",
                    "Untrusted database objects are not fully isolated.",
                ],
            }
        )
