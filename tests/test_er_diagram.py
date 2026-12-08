import pytest

from database_mcp.visualization.er_diagram import (
    generate_mermaid_er,
    infer_cardinality,
    safe_identifier,
    unique_identifier,
)


@pytest.fixture
def source():
    return {
        "schema": "public",
        "table": "orders",
        "columns": [
            {
                "column_name": "id",
                "data_type": "integer",
                "is_nullable": "NO",
                "is_primary_key": True,
                "is_foreign_key": False,
                "is_unique_key": False,
            },
            {
                "column_name": "customer_id",
                "data_type": "integer",
                "is_nullable": "NO",
                "is_primary_key": False,
                "is_foreign_key": True,
                "is_unique_key": False,
            },
        ],
        "unique_keys": [["id"]],
    }


@pytest.fixture
def target():
    return {
        "schema": "public",
        "table": "customers",
        "columns": [
            {
                "column_name": "id",
                "data_type": "integer",
                "is_nullable": "NO",
                "is_primary_key": True,
                "is_foreign_key": False,
                "is_unique_key": False,
            },
        ],
        "unique_keys": [["id"]],
    }


@pytest.fixture
def relationship():
    return {
        "source_schema": "public",
        "source_table": "orders",
        "source_columns": ["customer_id"],
        "target_schema": "public",
        "target_table": "customers",
        "target_columns": ["id"],
        "constraint_name": "orders_customer_id_fkey",
        "match_type": "simple",
    }


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("customers", "customers"),
        ("order items", "order_items"),
        ("order-items", "order_items"),
        ("123table", "_123table"),
        ("", "_"),
        ("a.b", "a_b"),
        ("numeric(10,2)", "numeric_10_2_"),
        ("double precision", "double_precision"),
    ],
)
def test_safe_identifier(value, expected):
    assert safe_identifier(value) == expected


def test_unique_identifier():
    used = set()

    assert unique_identifier("a-b", used) == "a_b"
    assert unique_identifier("a b", used) == "a_b_2"
    assert unique_identifier("a_b", used) == "a_b_3"


def test_one_to_many(source, relationship):
    result = infer_cardinality(
        relationship,
        source,
    )

    assert result["relationship_type"] == "one_to_many"
    assert result["target_cardinality"] == "exactly_one"
    assert result["source_cardinality"] == "zero_or_many"


def test_nullable_foreign_key(source, relationship):
    source["columns"][1]["is_nullable"] = "YES"

    result = infer_cardinality(
        relationship,
        source,
    )

    assert result["target_cardinality"] == "zero_or_one"


def test_unique_foreign_key(source, relationship):
    source["unique_keys"].append(["customer_id"])

    result = infer_cardinality(
        relationship,
        source,
    )

    assert result["relationship_type"] == "one_to_one"
    assert result["source_cardinality"] == "zero_or_one"


def test_composite_unique_key(source, relationship):
    source["unique_keys"] = [["id", "customer_id"]]

    result = infer_cardinality(
        relationship,
        source,
    )

    assert result["relationship_type"] == "one_to_many"


def test_composite_foreign_key(source, relationship):
    relationship["source_columns"] = [
        "id",
        "customer_id",
    ]

    source["unique_keys"] = [["id", "customer_id"]]

    result = infer_cardinality(
        relationship,
        source,
    )

    assert result["relationship_type"] == "one_to_one"


def test_match_full_partial_nullable(source, relationship):
    relationship["source_columns"] = [
        "id",
        "customer_id",
    ]
    relationship["match_type"] = "full"
    source["columns"][1]["is_nullable"] = "YES"

    result = infer_cardinality(
        relationship,
        source,
    )

    assert result["target_cardinality"] == "exactly_one"


def test_empty_diagram():
    assert generate_mermaid_er([], []) == "erDiagram"


def test_diagram_header(source):
    result = generate_mermaid_er([source], [])

    assert result.startswith("erDiagram\n")


def test_entity_generation(source):
    result = generate_mermaid_er([source], [])

    assert "public_orders {" in result


def test_primary_key(source):
    result = generate_mermaid_er([source], [])

    assert "integer id PK" in result


def test_foreign_key(source):
    result = generate_mermaid_er([source], [])

    assert "integer customer_id FK" in result


def test_unique_key(source):
    source["columns"][1]["is_unique_key"] = True

    result = generate_mermaid_er([source], [])

    assert "integer customer_id FK, UK" in result


def test_relationship_generation(
    source,
    target,
    relationship,
):
    result = generate_mermaid_er(
        [source, target],
        [relationship],
    )

    assert "public_customers ||..o{ public_orders" in result


def test_nullable_relationship(
    source,
    target,
    relationship,
):
    source["columns"][1]["is_nullable"] = "YES"

    result = generate_mermaid_er(
        [source, target],
        [relationship],
    )

    assert "public_customers |o..o{ public_orders" in result


def test_one_to_one_relationship(
    source,
    target,
    relationship,
):
    source["unique_keys"].append(["customer_id"])

    result = generate_mermaid_er(
        [source, target],
        [relationship],
    )

    assert "public_customers ||..o| public_orders" in result


def test_missing_target_excluded(source, relationship):
    result = generate_mermaid_er(
        [source],
        [relationship],
    )

    assert "public_customers" not in result


def test_hide_columns(source):
    result = generate_mermaid_er(
        [source],
        [],
        include_columns=False,
    )

    assert "public_orders" in result
    assert "integer" not in result


def test_self_reference(source, relationship):
    relationship["target_table"] = "orders"

    result = generate_mermaid_er(
        [source],
        [relationship],
    )

    assert "public_orders ||..o{ public_orders" in result


def test_identifier_collision(source):
    first = {
        **source,
        "table": "order-items",
    }

    second = {
        **source,
        "table": "order items",
    }

    result = generate_mermaid_er(
        [first, second],
        [],
    )

    assert "public_order_items {" in result
    assert "public_order_items_2 {" in result


def test_unsafe_metadata_sanitized(source):
    source["table"] = 'orders"\nmalicious'

    result = generate_mermaid_er([source], [])

    assert "public_orders__malicious" in result
    assert '"' not in result
