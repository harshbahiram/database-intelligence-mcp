import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.performance import explain_query
from database_mcp.security.sql_validator import QueryValidationError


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
    assert sum(
        analysis["operation_counts"].values()
    ) == analysis["node_count"]
