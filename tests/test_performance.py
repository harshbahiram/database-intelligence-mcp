import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.performance import explain_query
from database_mcp.security.sql_validator import QueryValidationError
from database_mcp.database.performance import (
    explain_query,
    analyze_indexes,
    get_index_usage_summary,
    detect_missing_foreign_key_indexes,
    recommend_indexes
)


def test_explain_query(pool: ConnectionPool) -> None:
    result = explain_query(
        pool,
        Settings(),
        "SELECT * FROM customers",
    )

    assert result["analyzed"] is False
    assert result["startup_cost"] >= 0
    assert result["total_cost"] >= result["startup_cost"]
    assert result["estimated_rows"] >= 0
    assert "Node Type" in result["plan"]


def test_explain_filtered_query(pool: ConnectionPool) -> None:
    result = explain_query(
        pool,
        Settings(),
        "SELECT * FROM customers WHERE id = 1",
    )

    assert "plan" in result
    assert result["estimated_rows"] >= 0


def test_explain_join_query(pool: ConnectionPool) -> None:
    result = explain_query(
        pool,
        Settings(),
        """
        SELECT o.id, c.name
        FROM orders o
        JOIN customers c ON c.id = o.customer_id
        """,
    )

    assert "Plans" in result["plan"]


def test_explain_aggregate_query(pool: ConnectionPool) -> None:
    result = explain_query(
        pool,
        Settings(),
        "SELECT COUNT(*) FROM customers",
    )

    assert result["estimated_rows"] == 1


def test_explain_without_execution(
    pool: ConnectionPool,
) -> None:
    result = explain_query(
        pool,
        Settings(),
        "SELECT * FROM customers",
    )

    assert result["analyzed"] is False
    assert "Actual Total Time" not in result["plan"]
    assert "Actual Rows" not in result["plan"]


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM customers",
        "DROP TABLE customers",
        "SELECT pg_sleep(10)",
        "SELECT 1; SELECT 2",
        "SELECT * FROM customers FOR UPDATE",
        "SELECT * FROM pg_catalog.pg_class",
        "",
    ],
)
def test_explain_prohibited_query(
    pool: ConnectionPool,
    query: str,
) -> None:
    with pytest.raises(QueryValidationError):
        explain_query(pool, Settings(), query)


def test_explain_includes_analysis(
    pool: ConnectionPool,
) -> None:
    result = explain_query(
        pool,
        Settings(),
        "SELECT * FROM customers",
    )

    analysis = result["analysis"]

    assert analysis["node_count"] >= 1
    assert "operation_counts" in analysis
    assert "findings" in analysis
    assert "highest_subtree_cost" in analysis


def test_explain_join_analysis(
    pool: ConnectionPool,
) -> None:
    result = explain_query(
        pool,
        Settings(),
        """
        SELECT o.id, c.name
        FROM orders o
        JOIN customers c ON c.id = o.customer_id
        """,
    )

    analysis = result["analysis"]

    assert analysis["node_count"] > 1
    assert sum(analysis["operation_counts"].values()) == analysis["node_count"]


def test_analyze_indexes(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(pool)

    assert len(indexes) >= 4
    assert all(index["schema"] == "public" for index in indexes)


def test_analyze_table_indexes(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(pool, table="customers")

    assert indexes
    assert all(index["table"] == "customers" for index in indexes)


def test_primary_key_index(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(pool, table="customers")

    primary = next(index for index in indexes if index["is_primary"])

    assert primary["is_unique"] is True
    assert primary["is_valid"] is True
    assert primary["index_type"] == "btree"
    assert primary["key_columns"] == ["id"]


def test_index_metadata(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(pool, table="customers")

    for index in indexes:
        assert index["size_bytes"] >= 0
        assert index["definition"].startswith("CREATE")
        assert isinstance(index["included_columns"], list)


def test_unknown_index_schema(pool: ConnectionPool) -> None:
    assert (
        analyze_indexes(
            pool,
            schema="unknown_schema",
        )
        == []
    )


def test_unknown_index_table(pool: ConnectionPool) -> None:
    assert (
        analyze_indexes(
            pool,
            table="unknown_table",
        )
        == []
    )


@pytest.mark.parametrize(
    ("schema", "table"),
    [
        ("public'; DROP SCHEMA public; --", None),
        ("public", "customers'; DROP TABLE customers; --"),
    ],
)
def test_index_discovery_sql_injection(
    pool: ConnectionPool,
    schema: str,
    table: str | None,
) -> None:
    assert (
        analyze_indexes(
            pool,
            schema=schema,
            table=table,
        )
        == []
    )


def test_composite_index(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(
        pool,
        schema="performance_test",
        table="events",
    )

    index = next(item for item in indexes if item["index_name"] == "events_composite_idx")

    assert index["key_columns"] == [
        "user_id",
        "created_at",
    ]


def test_covering_index(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(
        pool,
        schema="performance_test",
        table="events",
    )

    index = next(item for item in indexes if item["index_name"] == "events_covering_idx")

    assert index["key_columns"] == ["event_type"]
    assert index["included_columns"] == [
        "created_at",
        "active",
    ]


def test_partial_index(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(
        pool,
        schema="performance_test",
        table="events",
    )

    index = next(item for item in indexes if item["index_name"] == "events_partial_idx")

    assert index["is_partial"] is True
    assert index["predicate"] is not None


def test_expression_index(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(
        pool,
        schema="performance_test",
        table="events",
    )

    index = next(item for item in indexes if item["index_name"] == "events_expression_idx")

    assert index["is_expression"] is True
    assert "lower" in index["key_columns"][0].lower()


def test_hash_index(pool: ConnectionPool) -> None:
    indexes = analyze_indexes(
        pool,
        schema="performance_test",
        table="events",
    )

    index = next(item for item in indexes if item["index_name"] == "events_hash_idx")

    assert index["index_type"] == "hash"


def test_restricted_table_indexes(
    pool: ConnectionPool,
) -> None:
    indexes = analyze_indexes(
        pool,
        schema="security_test",
        table="accounts",
    )

    assert indexes == []


def test_index_usage_statistics(
    pool: ConnectionPool,
) -> None:
    indexes = analyze_indexes(
        pool,
        table="customers",
    )

    assert indexes

    for index in indexes:
        assert "index_scans" in index
        assert "tuples_read" in index
        assert "tuples_fetched" in index
        assert "usage_status" in index
        assert "supports_constraint" in index


def test_primary_index_protected(
    pool: ConnectionPool,
) -> None:
    indexes = analyze_indexes(
        pool,
        table="customers",
    )

    primary = next(index for index in indexes if index["is_primary"])

    assert primary["usage_status"] == "protected"
    assert primary["supports_constraint"] is True


def test_index_usage_summary(
    pool: ConnectionPool,
) -> None:
    result = get_index_usage_summary(
        pool,
        schema="performance_test",
        table="events",
    )

    summary = result["summary"]

    assert summary["total_indexes"] == 7
    assert summary["protected_indexes"] >= 1
    assert len(result["indexes"]) == 7
    assert "stats_reset" in result


def test_index_usage_summary_storage(
    pool: ConnectionPool,
) -> None:
    result = get_index_usage_summary(pool)

    expected_size = sum(index["size_bytes"] for index in result["indexes"])

    assert result["summary"]["total_size_bytes"] == expected_size


def test_index_usage_summary_unknown_table(
    pool: ConnectionPool,
) -> None:
    result = get_index_usage_summary(
        pool,
        table="unknown_table",
    )

    assert result["summary"]["total_indexes"] == 0
    assert result["indexes"] == []


def test_index_usage_summary_restricted_table(
    pool: ConnectionPool,
) -> None:
    result = get_index_usage_summary(
        pool,
        schema="security_test",
        table="accounts",
    )

    assert result["summary"]["total_indexes"] == 0
    assert result["indexes"] == []


def test_index_usage_classification_consistency(
    pool: ConnectionPool,
) -> None:
    result = get_index_usage_summary(pool)

    summary = result["summary"]

    classified = (
        summary["used_indexes"]
        + summary["potentially_unused_indexes"]
        + summary["protected_indexes"]
        + summary["invalid_indexes"]
        + summary["unknown_indexes"]
    )

    assert classified == summary["total_indexes"]

def test_missing_public_foreign_key_indexes(
    pool: ConnectionPool,
) -> None:
    result = detect_missing_foreign_key_indexes(pool)

    assert result["total_foreign_keys"] == 3
    assert result["missing_indexes"] == 3
    assert result["covered_foreign_keys"] == 0


def test_missing_foreign_key_columns(
    pool: ConnectionPool,
) -> None:
    result = detect_missing_foreign_key_indexes(pool)

    columns = {
        (finding["table"], tuple(finding["columns"]))
        for finding in result["findings"]
    }

    assert ("orders", ("customer_id",)) in columns
    assert ("order_items", ("order_id",)) in columns
    assert ("order_items", ("product_id",)) in columns


def test_composite_foreign_key_coverage(
    pool: ConnectionPool,
) -> None:
    result = detect_missing_foreign_key_indexes(
        pool,
        schema="fk_test",
    )

    assert result["total_foreign_keys"] == 2
    assert result["covered_foreign_keys"] == 1
    assert result["missing_indexes"] == 1

    finding = result["findings"][0]

    assert finding["table"] == "uncovered"
    assert finding["columns"] == [
        "region_id",
        "warehouse_id",
    ]


def test_missing_index_unknown_schema(
    pool: ConnectionPool,
) -> None:
    result = detect_missing_foreign_key_indexes(
        pool,
        schema="unknown_schema",
    )

    assert result["total_foreign_keys"] == 0
    assert result["findings"] == []


def test_index_key_column_names(
    pool: ConnectionPool,
) -> None:
    indexes = analyze_indexes(pool, table="customers")

    primary = next(
        index for index in indexes
        if index["is_primary"]
    )

    assert primary["key_column_names"] == ["id"]


def test_missing_index_schema_injection(
    pool: ConnectionPool,
) -> None:
    result = detect_missing_foreign_key_indexes(
        pool,
        schema="public'; DROP SCHEMA public; --",
    )

    assert result["findings"] == []

def test_public_index_recommendations(
    pool: ConnectionPool,
) -> None:
    result = recommend_indexes(pool)

    assert result["schema"] == "public"
    assert result["summary"]["total_foreign_keys"] == 3
    assert result["summary"]["missing_index_recommendations"] == 3


def test_recommended_index_sql(
    pool: ConnectionPool,
) -> None:
    result = recommend_indexes(pool)

    statements = {
        recommendation["sql"]
        for recommendation in result["recommendations"]
        if recommendation["type"] == "create_index"
    }

    assert (
        'CREATE INDEX ON "public"."orders" ("customer_id");'
        in statements
    )


def test_redundant_index_recommendation(
    pool: ConnectionPool,
) -> None:
    result = recommend_indexes(
        pool,
        schema="performance_test",
    )

    candidates = [
        recommendation
        for recommendation in result["recommendations"]
        if recommendation["type"] == "potentially_redundant_index"
    ]

    assert any(
        candidate["index"] == "events_user_idx"
        and candidate["covering_index"] == "events_composite_idx"
        for candidate in candidates
    )


def test_composite_index_recommendation(
    pool: ConnectionPool,
) -> None:
    result = recommend_indexes(
        pool,
        schema="fk_test",
    )

    candidates = [
        recommendation
        for recommendation in result["recommendations"]
        if recommendation["type"] == "create_index"
    ]

    assert len(candidates) == 1
    assert candidates[0]["table"] == "uncovered"
    assert candidates[0]["columns"] == [
        "region_id",
        "warehouse_id",
    ]


def test_recommendations_unknown_schema(
    pool: ConnectionPool,
) -> None:
    result = recommend_indexes(
        pool,
        schema="unknown_schema",
    )

    assert result["recommendations"] == []
    assert result["summary"]["total_recommendations"] == 0


def test_recommendations_summary_consistency(
    pool: ConnectionPool,
) -> None:
    result = recommend_indexes(pool)

    summary = result["summary"]

    assert summary["total_recommendations"] == len(
        result["recommendations"]
    )

    assert summary["total_recommendations"] == (
        summary["missing_index_recommendations"]
        + summary["redundant_index_candidates"]
        + summary["unused_index_candidates"]
    )


def test_recommendations_do_not_modify_database(
    pool: ConnectionPool,
) -> None:
    before = analyze_indexes(pool)

    recommend_indexes(pool)

    after = analyze_indexes(pool)

    assert {
        index["index_name"] for index in before
    } == {
        index["index_name"] for index in after
    }


def test_recommendations_restricted_schema(
    pool: ConnectionPool,
) -> None:
    result = recommend_indexes(
        pool,
        schema="security_test",
    )

    assert result["recommendations"] == []


def test_recommendations_schema_injection(
    pool: ConnectionPool,
) -> None:
    result = recommend_indexes(
        pool,
        schema="public'; DROP SCHEMA public; --",
    )

    assert result["recommendations"] == []