import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.schema import (
    describe_table,
    list_schemas,
    list_tables,
    get_relationships,
    get_table_statistics
)


def test_list_schemas(pool: ConnectionPool) -> None:
    schemas = list_schemas(pool)
    names = {schema["schema_name"] for schema in schemas}

    assert "public" in names


def test_system_schemas_excluded(pool: ConnectionPool) -> None:
    names = {schema["schema_name"] for schema in list_schemas(pool)}

    assert "pg_catalog" not in names
    assert "information_schema" not in names


def test_list_tables(pool: ConnectionPool) -> None:
    tables = list_tables(pool)
    names = {table["table_name"] for table in tables}

    assert {"customers", "products", "orders", "order_items"} <= names


def test_unknown_schema(pool: ConnectionPool) -> None:
    assert list_tables(pool, "nonexistent_schema") == []


def test_schema_sql_injection(pool: ConnectionPool) -> None:
    assert list_tables(pool, "public' OR '1'='1") == []


def test_describe_table(pool: ConnectionPool) -> None:
    result = describe_table(pool, "customers")

    assert result["schema"] == "public"
    assert result["table"] == "customers"
    assert len(result["columns"]) == 5

    columns = {column["column_name"]: column for column in result["columns"]}

    assert columns["id"]["data_type"] == "integer"
    assert columns["id"]["is_identity"] == "YES"
    assert columns["email"]["is_nullable"] == "YES"
    assert columns["name"]["is_nullable"] == "NO"


def test_primary_key_discovery(pool: ConnectionPool) -> None:
    result = describe_table(pool, "customers")

    assert any(
        constraint["constraint_type"] == "PRIMARY KEY" for constraint in result["constraints"]
    )


def test_foreign_key_discovery(pool: ConnectionPool) -> None:
    result = describe_table(pool, "orders")

    assert any(
        constraint["constraint_type"] == "FOREIGN KEY" and "customer_id" in constraint["definition"]
        for constraint in result["constraints"]
    )


def test_check_constraint_discovery(pool: ConnectionPool) -> None:
    result = describe_table(pool, "products")

    assert any(constraint["constraint_type"] == "CHECK" for constraint in result["constraints"])


def test_describe_unknown_table(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError, match="not found or inaccessible"):
        describe_table(pool, "nonexistent_table")


def test_describe_table_sql_injection(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError):
        describe_table(pool, "customers'; DROP TABLE customers; --")

def test_get_relationships(pool: ConnectionPool) -> None:
    relationships = get_relationships(pool)

    pairs = {
        (row["source_table"], row["target_table"])
        for row in relationships
    }

    assert {
        ("orders", "customers"),
        ("order_items", "orders"),
        ("order_items", "products"),
    } <= pairs


def test_relationship_columns(pool: ConnectionPool) -> None:
    relationships = get_relationships(pool)

    relationship = next(
        row for row in relationships
        if row["source_table"] == "orders"
        and row["target_table"] == "customers"
    )

    assert relationship["source_columns"] == ["customer_id"]
    assert relationship["target_columns"] == ["id"]


def test_relationships_unknown_schema(pool: ConnectionPool) -> None:
    assert get_relationships(pool, "nonexistent_schema") == []


def test_relationships_sql_injection(pool: ConnectionPool) -> None:
    assert get_relationships(pool, "public' OR '1'='1") == []


def test_get_table_statistics(pool: ConnectionPool) -> None:
    result = get_table_statistics(pool, "customers")

    assert result["table"] == "customers"
    assert result["schema"] == "public"
    assert result["index_count"] >= 1
    assert result["table_size_bytes"] >= 0
    assert result["index_size_bytes"] >= 0
    assert result["total_size_bytes"] >= result["table_size_bytes"]


def test_statistics_unknown_table(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError, match="not found or inaccessible"):
        get_table_statistics(pool, "nonexistent_table")


def test_statistics_sql_injection(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError):
        get_table_statistics(pool, "customers' OR '1'='1")

def test_composite_foreign_key(pool: ConnectionPool) -> None:
    relationships = get_relationships(pool, "schema_test")

    assert len(relationships) == 1

    relationship = relationships[0]

    assert relationship["source_table"] == "inventory"
    assert relationship["target_table"] == "warehouses"
    assert relationship["source_columns"] == [
        "region_id",
        "warehouse_id",
    ]
    assert relationship["target_columns"] == [
        "region_id",
        "warehouse_id",
    ]