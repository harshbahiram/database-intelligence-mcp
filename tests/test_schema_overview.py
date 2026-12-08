import pytest

from database_mcp.database.schema_overview import (
    discover_schemas,
    get_schema_overview,
    validate_schema_name,
)


def test_discover_schemas(pool):
    schemas = discover_schemas(pool)

    assert len(schemas) > 0


def test_public_schema_discovered(pool):
    schemas = discover_schemas(pool)

    assert "public" in {
        item["schema"] for item in schemas
    }


def test_system_schemas_excluded(pool):
    schemas = discover_schemas(pool)

    for item in schemas:
        assert item["schema"] != "information_schema"
        assert not item["schema"].startswith("pg_")


def test_schema_ordering(pool):
    schemas = discover_schemas(pool)

    names = [item["schema"] for item in schemas]

    assert names == sorted(names)


@pytest.mark.parametrize(
    "schema",
    ["", " ", "pg_catalog", "pg_toast", "information_schema"],
)
def test_invalid_schema_names(schema):
    with pytest.raises(ValueError):
        validate_schema_name(schema)


def test_valid_schema_name():
    validate_schema_name("public")


def test_public_overview(pool):
    result = get_schema_overview(pool, "public")

    assert result["schema"] == "public"
    assert result["summary"]["total_objects"] == 4


def test_table_count(pool):
    result = get_schema_overview(pool, "public")

    assert result["summary"]["tables"] == 4


def test_object_names(pool):
    result = get_schema_overview(pool, "public")

    names = {
        item["name"] for item in result["objects"]
    }

    assert names == {
        "customers",
        "products",
        "orders",
        "order_items",
    }


def test_object_types(pool):
    result = get_schema_overview(pool, "public")

    assert all(
        item["object_type"] == "table"
        for item in result["objects"]
    )


def test_column_counts(pool):
    result = get_schema_overview(pool, "public")

    assert all(
        item["column_count"] > 0
        for item in result["objects"]
    )


def test_total_column_count(pool):
    result = get_schema_overview(pool, "public")

    assert result["summary"]["total_columns"] == sum(
        item["column_count"]
        for item in result["objects"]
    )


def test_relationship_count(pool):
    result = get_schema_overview(pool, "public")

    assert result["summary"]["foreign_keys"] == 3


def test_relationship_metadata(pool):
    result = get_schema_overview(pool, "public")

    for relationship in result["relationships"]:
        assert relationship["source_schema"] == "public"
        assert relationship["source_columns"]
        assert relationship["target_columns"]


def test_composite_relationship(pool):
    result = get_schema_overview(
        pool,
        "schema_test",
    )

    assert any(
        len(item["source_columns"]) == 2
        for item in result["relationships"]
    )


def test_restricted_schema(pool):
    result = get_schema_overview(
        pool,
        "security_test",
    )

    assert result["summary"]["total_objects"] == 0
    assert result["objects"] == []


def test_unknown_schema(pool):
    with pytest.raises(ValueError):
        get_schema_overview(pool, "unknown_schema")


def test_schema_injection(pool):
    with pytest.raises(ValueError):
        get_schema_overview(
            pool,
            "public'; DROP SCHEMA public; --",
        )


def test_object_limit(pool):
    result = get_schema_overview(
        pool,
        "public",
        limit=2,
    )

    assert result["returned_objects"] == 2
    assert result["summary"]["total_objects"] == 4
    assert result["objects_truncated"] is True


def test_relationship_limit(pool):
    result = get_schema_overview(
        pool,
        "public",
        limit=1,
    )

    assert result["returned_relationships"] == 1
    assert result["relationships_truncated"] is True


def test_no_truncation(pool):
    result = get_schema_overview(pool, "public")

    assert result["objects_truncated"] is False
    assert result["relationships_truncated"] is False


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_limit(pool, limit):
    with pytest.raises(ValueError):
        get_schema_overview(
            pool,
            "public",
            limit=limit,
        )


def test_generated_timestamp(pool):
    result = get_schema_overview(pool, "public")

    assert result["generated_at"]


def test_object_ordering(pool):
    result = get_schema_overview(pool, "public")

    names = [
        item["name"]
        for item in result["objects"]
    ]

    assert names == sorted(names)


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        get_schema_overview(pool, "invalid_schema")

    result = get_schema_overview(pool, "public")

    assert result["summary"]["tables"] == 4