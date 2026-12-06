import pytest
from sqlglot import exp

from database_mcp.security.sql_validator import (
    QueryValidationError,
    validate_sql,
)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM customers",
        "SELECT id, name FROM customers",
        "SELECT COUNT(*) FROM orders",
        "SELECT * FROM products WHERE price > 100",
        "SELECT * FROM customers ORDER BY id LIMIT 5",
        "SELECT * FROM customers;",
        "WITH c AS (SELECT * FROM customers) SELECT * FROM c",
        "SELECT id FROM customers UNION SELECT id FROM products",
        "SELECT 'DELETE FROM customers' AS message",
    ],
)
def test_valid_queries(query: str) -> None:
    assert isinstance(validate_sql(query), exp.Query)


@pytest.mark.parametrize(
    "query",
    [
        "",
        "   ",
        "INSERT INTO customers (name) VALUES ('Test')",
        "UPDATE customers SET name = 'Test'",
        "DELETE FROM customers",
        "DROP TABLE customers",
        "ALTER TABLE customers ADD COLUMN age INT",
        "TRUNCATE TABLE customers",
        "CREATE TABLE test (id INT)",
        "SELECT * FROM customers; DROP TABLE customers",
        "SELECT 1; SELECT 2",
        "SELECT * INTO new_customers FROM customers",
        "SELECT * FROM customers FOR UPDATE",
        """
        WITH deleted AS (
            DELETE FROM customers RETURNING *
        )
        SELECT * FROM deleted
        """,
    ],
)
def test_invalid_queries(query: str) -> None:
    with pytest.raises(QueryValidationError):
        validate_sql(query)


def test_query_length_limit() -> None:
    with pytest.raises(QueryValidationError, match="maximum length"):
        validate_sql("SELECT 123456789", max_length=10)


def test_invalid_sql_syntax() -> None:
    with pytest.raises(QueryValidationError):
        validate_sql("SELECT * FROM (")


@pytest.mark.parametrize(
    "query",
    [
        "SELECT COUNT(*) FROM customers",
        "SELECT SUM(price) FROM products",
        "SELECT AVG(price) FROM products",
        "SELECT LOWER(name) FROM customers",
        "SELECT COALESCE(email, 'Unknown') FROM customers",
        "SELECT ROUND(AVG(price), 2) FROM products",
        "SELECT ROW_NUMBER() OVER (ORDER BY id) FROM customers",
    ],
)
def test_allowed_functions(query: str) -> None:
    assert isinstance(validate_sql(query), exp.Query)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT pg_sleep(100)",
        "SELECT pg_advisory_lock(123)",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT set_config('statement_timeout', '0', false)",
        "SELECT nextval('customers_id_seq')",
        "SELECT custom_function()",
        "SELECT pg_catalog.pg_sleep(10)",
        "SELECT public.lower('test')",
        "SELECT COALESCE(pg_sleep(10), NULL)",
    ],
)
def test_prohibited_functions(query: str) -> None:
    with pytest.raises(QueryValidationError):
        validate_sql(query)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM pg_catalog.pg_class",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM pg_catalog.pg_namespace",
        "SELECT * FROM pg_toast.example",
        "SELECT * FROM another_db.public.customers",
        """
        WITH metadata AS (
            SELECT * FROM pg_catalog.pg_class
        )
        SELECT * FROM metadata
        """,
    ],
)
def test_prohibited_schema_access(query: str) -> None:
    with pytest.raises(QueryValidationError):
        validate_sql(query)
