from mcp.server.fastmcp import Context, FastMCP
from pydantic import RootModel

from database_mcp.contracts import AuditResult
from database_mcp.database.audit import (
    generate_audit_report as db_generate_audit_report,
)
from database_mcp.security.runtime import database_tool


def register_audit_tools(mcp: FastMCP) -> None:
    """Register comprehensive database audit tools."""

    @mcp.tool()
    @database_tool
    def generate_audit_report(
        ctx: Context,
        schema: str = "public",
        sections: list[str] | None = None,
        unique_columns_by_table: dict[str, list[str]] | None = None,
        max_tables: int = 10,
        limit: int | None = None,
    ) -> RootModel[AuditResult]:
        """Generate a comprehensive read-only database audit.

        Data quality analysis must be explicitly selected
        because it may require scanning table records.
        """

        app = ctx.request_context.lifespan_context

        return RootModel[AuditResult](
            db_generate_audit_report(
                pool=app.pool,
                settings=app.settings,
                schema=schema,
                sections=sections,
                unique_columns_by_table=unique_columns_by_table,
                max_tables=max_tables,
                limit=limit,
            )
        )
