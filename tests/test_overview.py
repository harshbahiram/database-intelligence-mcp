from datetime import datetime

from database_mcp.config import Settings
from database_mcp.database.overview import get_database_overview


def test_database_name(pool):
    result = get_database_overview(pool)

    assert result["database"] == Settings().db_name


def test_database_engine(pool):
    result = get_database_overview(pool)

    assert result["engine"] == "PostgreSQL"


def test_database_version(pool):
    result = get_database_overview(pool)

    assert result["version"]


def test_read_only_access(pool):
    result = get_database_overview(pool)

    assert result["read_only"] is True


def test_database_size(pool):
    result = get_database_overview(pool)

    assert result["size_bytes"] > 0
    assert isinstance(result["size"], str)


def test_generated_timestamp(pool):
    result = get_database_overview(pool)

    timestamp = datetime.fromisoformat(
        result["generated_at"]
    )

    assert timestamp.tzinfo is not None


def test_public_schema_exists(pool):
    result = get_database_overview(pool)

    schemas = {
        item["schema"]
        for item in result["schemas"]
    }

    assert "public" in schemas


def test_public_table_count(pool):
    result = get_database_overview(pool)

    public = next(
        item
        for item in result["schemas"]
        if item["schema"] == "public"
    )

    assert public["table_count"] == 4


def test_schema_count_consistency(pool):
    result = get_database_overview(pool)

    assert result["summary"]["schema_count"] == len(
        result["schemas"]
    )


def test_table_count_consistency(pool):
    result = get_database_overview(pool)

    assert result["summary"]["table_count"] == sum(
        item["table_count"]
        for item in result["schemas"]
    )


def test_view_count_consistency(pool):
    result = get_database_overview(pool)

    assert result["summary"]["view_count"] == sum(
        item["view_count"]
        for item in result["schemas"]
    )


def test_materialized_view_count_consistency(pool):
    result = get_database_overview(pool)

    assert result["summary"]["materialized_view_count"] == sum(
        item["materialized_view_count"]
        for item in result["schemas"]
    )


def test_system_schemas_excluded(pool):
    result = get_database_overview(pool)

    for item in result["schemas"]:
        assert item["schema"] != "information_schema"
        assert not item["schema"].startswith("pg_")


def test_restricted_table_excluded(pool):
    result = get_database_overview(pool)

    security = next(
        item
        for item in result["schemas"]
        if item["schema"] == "security_test"
    )

    assert security["table_count"] == 0


def test_schema_ordering(pool):
    result = get_database_overview(pool)

    schemas = [
        item["schema"]
        for item in result["schemas"]
    ]

    assert schemas == sorted(schemas)


def test_non_negative_counts(pool):
    result = get_database_overview(pool)

    for item in result["schemas"]:
        assert item["table_count"] >= 0
        assert item["view_count"] >= 0
        assert item["materialized_view_count"] >= 0


def test_health_status(pool):
    result = get_database_overview(pool)

    assert result["health"]["status"] in {
        "healthy",
        "warning",
        "critical",
    }


def test_health_finding_count(pool):
    result = get_database_overview(pool)

    assert result["health"]["finding_count"] >= 0


def test_database_uptime(pool):
    result = get_database_overview(pool)

    assert result["health"]["uptime_seconds"] >= 0


def test_no_connection_credentials(pool):
    result = get_database_overview(pool)

    assert "password" not in result
    assert "connection_string" not in result
    assert "dsn" not in result
    assert "db_password" not in result


def test_repeated_resource_generation(pool):
    first = get_database_overview(pool)
    second = get_database_overview(pool)

    assert first["database"] == second["database"]