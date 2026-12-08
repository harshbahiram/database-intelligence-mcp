from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database import data_quality as db_quality
from database_mcp.database.profiling import profile_column as db_profile_column
from database_mcp.database.quality_score import score_table_quality as db_score_table_quality
from database_mcp.database.quality_report import (
    generate_data_quality_report as db_generate_data_quality_report,
)
from database_mcp.security.errors import handle_tool_errors


def register_data_quality_tools(mcp: FastMCP) -> None:

    @mcp.tool()
    @handle_tool_errors
    def detect_duplicates(
        ctx: Context,
        table: str,
        columns: list[str],
        schema: str = "public",
        limit: int | None = None,
    ) -> dict:
        """Detect duplicate records based on selected columns."""

        app = ctx.request_context.lifespan_context

        return db_quality.detect_duplicates(
            pool=app.pool,
            settings=app.settings,
            table=table,
            columns=columns,
            schema=schema,
            limit=limit,
        )

    @mcp.tool()
    @handle_tool_errors
    def detect_null_values(
        ctx: Context,
        table: str,
        columns: list[str] | None = None,
        schema: str = "public",
    ) -> dict:
        """Analyze missing values and data completeness."""

        app = ctx.request_context.lifespan_context

        return db_quality.detect_null_values(
            pool=app.pool,
            table=table,
            columns=columns,
            schema=schema,
        )

    @mcp.tool()
    @handle_tool_errors
    def detect_orphan_records(
        ctx: Context,
        source_table: str,
        source_columns: list[str],
        target_table: str,
        target_columns: list[str],
        source_schema: str = "public",
        target_schema: str = "public",
        match_type: str = "simple",
        limit: int | None = None,
    ) -> dict:
        """Detect invalid references between two database tables."""

        app = ctx.request_context.lifespan_context

        return db_quality.detect_orphan_records(
            pool=app.pool,
            settings=app.settings,
            source_table=source_table,
            source_columns=source_columns,
            target_table=target_table,
            target_columns=target_columns,
            source_schema=source_schema,
            target_schema=target_schema,
            match_type=match_type,
            limit=limit,
        )

    @mcp.tool()
    @handle_tool_errors
    def profile_column(
        ctx: Context,
        table: str,
        column: str,
        schema: str = "public",
        top_values_limit: int = 10,
        include_top_values: bool = False,
    ) -> dict:
        """Analyze column statistics, completeness and value distribution."""

        app = ctx.request_context.lifespan_context

        return db_profile_column(
            pool=app.pool,
            settings=app.settings,
            table=table,
            column=column,
            schema=schema,
            top_values_limit=top_values_limit,
            include_top_values=include_top_values,
        )

    @mcp.tool()
    @handle_tool_errors
    def score_table_quality(
        ctx: Context,
        table: str,
        schema: str = "public",
        columns: list[str] | None = None,
        unique_columns: list[str] | None = None,
        include_integrity: bool = True,
        weights: dict[str, float] | None = None,
    ) -> dict:
        """Calculate an explainable table data quality score."""

        app = ctx.request_context.lifespan_context

        return db_score_table_quality(
            pool=app.pool,
            settings=app.settings,
            table=table,
            schema=schema,
            columns=columns,
            unique_columns=unique_columns,
            include_integrity=include_integrity,
            weights=weights,
        )

    @mcp.tool()
    @handle_tool_errors
    def generate_data_quality_report(
        ctx: Context,
        schema: str = "public",
        table: str | None = None,
        unique_columns_by_table: dict[str, list[str]] | None = None,
        include_integrity: bool = True,
        weights: dict[str, float] | None = None,
        max_tables: int = 10,
    ) -> dict:
        """Generate a comprehensive table or schema data quality audit."""

        app = ctx.request_context.lifespan_context

        return db_generate_data_quality_report(
            pool=app.pool,
            settings=app.settings,
            schema=schema,
            table=table,
            unique_columns_by_table=unique_columns_by_table,
            include_integrity=include_integrity,
            weights=weights,
            max_tables=max_tables,
        )
