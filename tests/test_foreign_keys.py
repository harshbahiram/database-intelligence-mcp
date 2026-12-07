import pytest

from database_mcp.analyzers.foreign_keys import (
    covers_foreign_key,
    find_missing_foreign_key_indexes,
)


def make_index(**overrides) -> dict:
    return {
        "schema": "public",
        "table": "orders",
        "index_type": "btree",
        "is_valid": True,
        "is_ready": True,
        "is_partial": False,
        "is_expression": False,
        "key_column_names": ["customer_id"],
        **overrides,
    }


def make_relationship(**overrides) -> dict:
    return {
        "source_schema": "public",
        "source_table": "orders",
        "source_columns": ["customer_id"],
        "target_schema": "public",
        "target_table": "customers",
        "constraint_name": "orders_customer_id_fkey",
        **overrides,
    }


@pytest.mark.parametrize(
    ("keys", "columns", "expected"),
    [
        (["customer_id"], ["customer_id"], True),
        (["customer_id", "id"], ["customer_id"], True),
        (["id", "customer_id"], ["customer_id"], False),
        (["a", "b"], ["a", "b"], True),
        (["b", "a"], ["a", "b"], True),
        (["a", "b", "c"], ["a", "b"], True),
        (["a"], ["a", "b"], False),
        (["c", "a", "b"], ["a", "b"], False),
        (["a"], [], False),
        (["Customer ID"], ["Customer ID"], True),
    ],
)
def test_index_coverage(
    keys: list[str],
    columns: list[str],
    expected: bool,
) -> None:
    index = make_index(key_column_names=keys)

    assert covers_foreign_key(index, columns) is expected


@pytest.mark.parametrize(
    "overrides",
    [
        {"is_valid": False},
        {"is_ready": False},
        {"is_partial": True},
        {"is_expression": True},
        {"index_type": "hash"},
    ],
)
def test_unsuitable_index(overrides: dict) -> None:
    index = make_index(**overrides)

    assert not covers_foreign_key(
        index,
        ["customer_id"],
    )


def test_included_column_not_key() -> None:
    index = make_index(
        key_column_names=["a"],
        included_columns=["b"],
    )

    assert not covers_foreign_key(index, ["a", "b"])


def test_missing_foreign_key_index() -> None:
    findings = find_missing_foreign_key_indexes(
        [make_relationship()],
        [],
    )

    assert len(findings) == 1
    assert findings[0]["table"] == "orders"
    assert findings[0]["columns"] == ["customer_id"]


def test_covered_foreign_key() -> None:
    findings = find_missing_foreign_key_indexes(
        [make_relationship()],
        [make_index()],
    )

    assert findings == []


def test_index_on_different_table() -> None:
    findings = find_missing_foreign_key_indexes(
        [make_relationship()],
        [make_index(table="products")],
    )

    assert len(findings) == 1


def test_index_on_different_schema() -> None:
    findings = find_missing_foreign_key_indexes(
        [make_relationship()],
        [make_index(schema="another_schema")],
    )

    assert len(findings) == 1


def test_no_foreign_keys() -> None:
    assert (
        find_missing_foreign_key_indexes(
            [],
            [make_index()],
        )
        == []
    )
