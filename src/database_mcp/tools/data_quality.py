from mcp.server.fastmcp import Context, FastMCP

from database_mcp.database import data_quality as db_quality
from database_mcp.database.profiling import profile_column as db_profile_column

def register_data_quality_tools(mcp: FastMCP) -> None:

    @mcp.tool()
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