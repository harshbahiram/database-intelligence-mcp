import pytest

from database_mcp.database.diagram import generate_er_diagram


def test_public_schema(pool):
    result = generate_er_diagram(pool)

    assert result["schema"] == "public"
    assert result["included_tables"] == 4


def test_diagram_format(pool):
    result = generate_er_diagram(pool)

    assert result["format"] == "mermaid"
    assert result["diagram"].startswith("erDiagram")


def test_entity_names(pool):
    result = generate_er_diagram(pool)

    names = {entity["table"] for entity in result["entities"]}

    assert names == {
        "customers",
        "orders",
        "products",
        "order_items",
    }


def test_relationship_count(pool):
    result = generate_er_diagram(pool)

    assert result["relationship_count"] == 3


def test_relationship_types(pool):
    result = generate_er_diagram(pool)

    assert all(
        relationship["relationship_type"] == "one_to_many"
        for relationship in result["relationships"]
    )


def test_primary_keys(pool):
    result = generate_er_diagram(pool)

    for entity in result["entities"]:
        assert any(column["is_primary_key"] for column in entity["columns"])


def test_foreign_keys(pool):
    result = generate_er_diagram(
        pool,
        tables=["orders"],
    )

    columns = {column["column_name"]: column for column in result["entities"][0]["columns"]}

    assert columns["customer_id"]["is_foreign_key"]


def test_column_count(pool):
    result = generate_er_diagram(pool)

    assert result["column_count"] == sum(len(entity["columns"]) for entity in result["entities"])


def test_selected_tables(pool):
    result = generate_er_diagram(
        pool,
        tables=["customers", "orders"],
    )

    assert result["included_tables"] == 2
    assert result["relationship_count"] == 1


def test_single_table(pool):
    result = generate_er_diagram(
        pool,
        tables=["customers"],
    )

    assert result["included_tables"] == 1
    assert result["relationship_count"] == 0


def test_hide_columns(pool):
    result = generate_er_diagram(
        pool,
        include_columns=False,
    )

    assert all("columns" not in entity for entity in result["entities"])


def test_table_limit(pool):
    result = generate_er_diagram(
        pool,
        max_tables=2,
    )

    assert result["included_tables"] == 2
    assert result["total_tables"] == 4
    assert result["truncated"] is True


def test_not_truncated(pool):
    result = generate_er_diagram(
        pool,
        max_tables=10,
    )

    assert result["truncated"] is False


def test_unknown_schema(pool):
    result = generate_er_diagram(
        pool,
        schema="unknown_schema",
    )

    assert result["included_tables"] == 0
    assert result["diagram"] == "erDiagram"


def test_unknown_table(pool):
    with pytest.raises(ValueError):
        generate_er_diagram(
            pool,
            tables=["unknown_table"],
        )


def test_empty_table_selection(pool):
    with pytest.raises(ValueError):
        generate_er_diagram(
            pool,
            tables=[],
        )


def test_duplicate_table_selection(pool):
    with pytest.raises(ValueError):
        generate_er_diagram(
            pool,
            tables=["customers", "customers"],
        )


@pytest.mark.parametrize(
    "max_tables",
    [0, -1, 51],
)
def test_invalid_table_limit(pool, max_tables):
    with pytest.raises(ValueError):
        generate_er_diagram(
            pool,
            max_tables=max_tables,
        )


@pytest.mark.parametrize(
    "schema",
    [
        "pg_catalog",
        "information_schema",
        "pg_toast",
    ],
)
def test_system_schema_rejected(pool, schema):
    with pytest.raises(ValueError):
        generate_er_diagram(
            pool,
            schema=schema,
        )


def test_restricted_schema(pool):
    result = generate_er_diagram(
        pool,
        schema="security_test",
    )

    assert result["included_tables"] == 0


def test_restricted_table(pool):
    with pytest.raises(ValueError):
        generate_er_diagram(
            pool,
            schema="security_test",
            tables=["accounts"],
        )


def test_composite_relationship(pool):
    result = generate_er_diagram(
        pool,
        schema="schema_test",
    )

    relationship = next(
        item for item in result["relationships"] if item["source_table"] == "inventory"
    )

    assert len(relationship["source_columns"]) == 2
    assert len(relationship["target_columns"]) == 2


def test_composite_primary_key(pool):
    result = generate_er_diagram(
        pool,
        schema="schema_test",
        tables=["warehouses"],
    )

    primary_keys = {
        column["column_name"]
        for column in result["entities"][0]["columns"]
        if column["is_primary_key"]
    }

    assert primary_keys == {
        "region_id",
        "warehouse_id",
    }


def test_schema_injection(pool):
    result = generate_er_diagram(
        pool,
        schema="public'; DROP SCHEMA public; --",
    )

    assert result["included_tables"] == 0


def test_table_injection(pool):
    with pytest.raises(ValueError):
        generate_er_diagram(
            pool,
            tables=["customers'; DROP TABLE customers; --"],
        )


def test_relationship_endpoints(pool):
    result = generate_er_diagram(
        pool,
        max_tables=2,
    )

    entities = {(entity["schema"], entity["table"]) for entity in result["entities"]}

    for relationship in result["relationships"]:
        assert (
            relationship["source_schema"],
            relationship["source_table"],
        ) in entities

        assert (
            relationship["target_schema"],
            relationship["target_table"],
        ) in entities


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        generate_er_diagram(
            pool,
            tables=["invalid"],
        )

    assert generate_er_diagram(pool)["included_tables"] == 4
