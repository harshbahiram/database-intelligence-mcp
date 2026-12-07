import pytest

from database_mcp.analyzers.index_recommendations import (
    find_redundant_indexes,
    generate_create_index_sql,
    recommend_missing_indexes,
    recommend_unused_indexes,
)


def make_finding(**overrides) -> dict:
    return {
        "schema": "public",
        "table": "orders",
        "columns": ["customer_id"],
        **overrides,
    }


def make_index(**overrides) -> dict:
    return {
        "schema": "public",
        "table": "orders",
        "index_name": "orders_customer_idx",
        "index_type": "btree",
        "is_valid": True,
        "is_ready": True,
        "is_primary": False,
        "is_unique": False,
        "is_partial": False,
        "is_expression": False,
        "supports_constraint": False,
        "key_columns": ["customer_id"],
        "included_columns": [],
        "size_bytes": 16384,
        "usage_status": "potentially_unused",
        **overrides,
    }


def make_wider_index(**overrides) -> dict:
    return make_index(
        **{
            "index_name": "orders_composite_idx",
            "key_columns": ["customer_id", "order_date"],
            **overrides,
        }
    )


def test_generate_index_sql() -> None:
    result = generate_create_index_sql(
        "public",
        "orders",
        ["customer_id"],
    )

    assert result == ('CREATE INDEX ON "public"."orders" ("customer_id");')


def test_generate_composite_index_sql() -> None:
    result = generate_create_index_sql(
        "public",
        "orders",
        ["customer_id", "order_date"],
    )

    assert result == ('CREATE INDEX ON "public"."orders" ("customer_id", "order_date");')


def test_quoted_identifiers() -> None:
    result = generate_create_index_sql(
        "Sales",
        "Customer Orders",
        ["Customer ID"],
    )

    assert result == ('CREATE INDEX ON "Sales"."Customer Orders" ("Customer ID");')


def test_identifier_injection_escaping() -> None:
    result = generate_create_index_sql(
        "public",
        'orders"; DROP TABLE customers; --',
        ["customer_id"],
    )

    assert result == (
        'CREATE INDEX ON "public"."orders""; DROP TABLE customers; --" ("customer_id");'
    )


def test_empty_index_columns() -> None:
    with pytest.raises(ValueError):
        generate_create_index_sql(
            "public",
            "orders",
            [],
        )


def test_missing_index_recommendation() -> None:
    result = recommend_missing_indexes([make_finding()])

    assert len(result) == 1
    assert result[0]["type"] == "create_index"
    assert result[0]["reason"] == "missing_foreign_key_index"
    assert "CREATE INDEX" in result[0]["sql"]


def test_duplicate_recommendations() -> None:
    result = recommend_missing_indexes(
        [
            make_finding(),
            make_finding(),
        ]
    )

    assert len(result) == 1


def test_composite_recommendation_deduplication() -> None:
    result = recommend_missing_indexes(
        [
            make_finding(columns=["a", "b"]),
            make_finding(columns=["b", "a"]),
        ]
    )

    assert len(result) == 1


def test_different_tables_not_deduplicated() -> None:
    result = recommend_missing_indexes(
        [
            make_finding(table="orders"),
            make_finding(table="invoices"),
        ]
    )

    assert len(result) == 2


def test_no_missing_index_recommendations() -> None:
    assert recommend_missing_indexes([]) == []


def test_redundant_index_candidate() -> None:
    result = find_redundant_indexes(
        [
            make_index(),
            make_wider_index(),
        ]
    )

    assert len(result) == 1
    assert result[0]["index"] == "orders_customer_idx"
    assert result[0]["covering_index"] == "orders_composite_idx"


@pytest.mark.parametrize(
    "overrides",
    [
        {"is_primary": True},
        {"is_unique": True},
        {"supports_constraint": True},
        {"is_partial": True},
        {"is_expression": True},
        {"is_valid": False},
        {"is_ready": False},
        {"index_type": "hash"},
        {"included_columns": ["status"]},
    ],
)
def test_protected_or_unsuitable_index(
    overrides: dict,
) -> None:
    result = find_redundant_indexes(
        [
            make_index(**overrides),
            make_wider_index(),
        ]
    )

    assert result == []


def test_different_index_prefix() -> None:
    result = find_redundant_indexes(
        [
            make_index(),
            make_wider_index(
                key_columns=["order_date", "customer_id"],
            ),
        ]
    )

    assert result == []


def test_different_index_tables() -> None:
    result = find_redundant_indexes(
        [
            make_index(),
            make_wider_index(table="invoices"),
        ]
    )

    assert result == []


def test_different_index_schemas() -> None:
    result = find_redundant_indexes(
        [
            make_index(),
            make_wider_index(schema="archive"),
        ]
    )

    assert result == []


def test_equal_length_indexes() -> None:
    result = find_redundant_indexes(
        [
            make_index(),
            make_wider_index(
                key_columns=["customer_id"],
            ),
        ]
    )

    assert result == []


def test_partial_covering_index() -> None:
    result = find_redundant_indexes(
        [
            make_index(),
            make_wider_index(is_partial=True),
        ]
    )

    assert result == []


def test_unused_index_recommendation() -> None:
    result = recommend_unused_indexes(
        [
            make_index(),
        ]
    )

    assert len(result) == 1
    assert result[0]["type"] == "review_unused_index"
    assert "sql" not in result[0]


@pytest.mark.parametrize(
    "status",
    ["used", "protected", "invalid", "unknown"],
)
def test_non_unused_indexes(status: str) -> None:
    result = recommend_unused_indexes(
        [
            make_index(usage_status=status),
        ]
    )

    assert result == []


def test_empty_redundancy_analysis() -> None:
    assert find_redundant_indexes([]) == []
