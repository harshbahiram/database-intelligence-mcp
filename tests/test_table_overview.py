import pytest

from database_mcp.database.table_overview import (
    get_table_overview,
    validate_table_access,
)


def test_valid_table_access(pool):
    validate_table_access(
        pool,
        "public",
        "customers",
    )


def test_table_overview(pool):
    result = get_table_overview(pool, "customers")

    assert result["schema"] == "public"
    assert result["table"] == "customers"


@pytest.mark.parametrize(
    "table",
    ["customers", "orders", "order_items", "products"],
)
def test_public_tables(pool, table):
    result = get_table_overview(pool, table)

    assert result["table"] == table
    assert result["columns"]


def test_column_metadata(pool):
    result = get_table_overview(pool, "customers")

    names = {
        item["column_name"]
        for item in result["columns"]
    }

    assert {"id", "name", "email"}.issubset(names)


def test_column_count(pool):
    result = get_table_overview(pool, "customers")

    assert result["summary"]["column_count"] == len(
        result["columns"]
    )


def test_constraints(pool):
    result = get_table_overview(pool, "customers")

    assert result["constraints"]


def test_constraint_count(pool):
    result = get_table_overview(pool, "customers")

    assert result["summary"]["constraint_count"] == len(
        result["constraints"]
    )


def test_indexes(pool):
    result = get_table_overview(pool, "customers")

    assert result["indexes"]


def test_primary_index(pool):
    result = get_table_overview(pool, "customers")

    assert any(
        item["is_primary"]
        for item in result["indexes"]
    )


def test_index_count(pool):
    result = get_table_overview(pool, "customers")

    assert result["summary"]["index_count"] == len(
        result["indexes"]
    )


def test_table_statistics(pool):
    result = get_table_overview(pool, "customers")

    assert result["statistics"]["total_size_bytes"] > 0


def test_outgoing_relationships(pool):
    result = get_table_overview(pool, "orders")

    assert any(
        item["target_table"] == "customers"
        for item in result["relationships"]["outgoing"]
    )


def test_incoming_relationships(pool):
    result = get_table_overview(pool, "customers")

    assert any(
        item["source_table"] == "orders"
        for item in result["relationships"]["incoming"]
    )


def test_relationship_counts(pool):
    result = get_table_overview(pool, "orders")

    assert result["summary"]["outgoing_relationships"] == len(
        result["relationships"]["outgoing"]
    )

    assert result["summary"]["incoming_relationships"] == len(
        result["relationships"]["incoming"]
    )


def test_composite_relationship(pool):
    result = get_table_overview(
        pool,
        table="inventory",
        schema="schema_test",
    )

    assert any(
        len(item["source_columns"]) == 2
        for item in result["relationships"]["outgoing"]
    )


def test_custom_schema(pool):
    result = get_table_overview(
        pool,
        table="events",
        schema="performance_test",
    )

    assert result["schema"] == "performance_test"
    assert result["summary"]["index_count"] >= 7


def test_restricted_table(pool):
    with pytest.raises(ValueError):
        get_table_overview(
            pool,
            table="accounts",
            schema="security_test",
        )


def test_unknown_table(pool):
    with pytest.raises(ValueError):
        get_table_overview(pool, "unknown_table")


def test_unknown_schema(pool):
    with pytest.raises(ValueError):
        get_table_overview(
            pool,
            table="customers",
            schema="unknown_schema",
        )


@pytest.mark.parametrize("table", ["", " "])
def test_empty_table_name(pool, table):
    with pytest.raises(ValueError):
        get_table_overview(pool, table)


@pytest.mark.parametrize(
    "schema",
    ["pg_catalog", "information_schema", "pg_toast"],
)
def test_system_schema(pool, schema):
    with pytest.raises(ValueError):
        get_table_overview(
            pool,
            table="customers",
            schema=schema,
        )


def test_table_name_injection(pool):
    with pytest.raises(ValueError):
        get_table_overview(
            pool,
            table="customers'; DROP TABLE customers; --",
        )


def test_schema_name_injection(pool):
    with pytest.raises(ValueError):
        get_table_overview(
            pool,
            table="customers",
            schema="public'; DROP SCHEMA public; --",
        )


def test_column_limit(pool):
    result = get_table_overview(
        pool,
        table="customers",
        limit=2,
    )

    assert len(result["columns"]) == 2
    assert result["truncated"]["columns"] is True
    assert result["summary"]["column_count"] > 2


def test_index_limit(pool):
    result = get_table_overview(
        pool,
        table="events",
        schema="performance_test",
        limit=2,
    )

    assert len(result["indexes"]) == 2
    assert result["truncated"]["indexes"] is True


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_limit(pool, limit):
    with pytest.raises(ValueError):
        get_table_overview(
            pool,
            table="customers",
            limit=limit,
        )


def test_generated_timestamp(pool):
    result = get_table_overview(pool, "customers")

    assert result["generated_at"]


def test_no_raw_records(pool):
    result = get_table_overview(pool, "customers")

    assert "rows" not in result
    assert "samples" not in result
    assert "records" not in result


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        get_table_overview(pool, "invalid_table")

    result = get_table_overview(pool, "customers")

    assert result["table"] == "customers"