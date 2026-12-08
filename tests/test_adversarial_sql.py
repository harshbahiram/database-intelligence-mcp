import pytest

from database_mcp.security.sql_validator import (
    QueryValidationError,
    validate_sql,
)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT 1; DELETE FROM customers",
        "SELECT 1; DROP TABLE customers",
        "SELECT 1; UPDATE customers SET name = 'test'",
        "SELECT 1; TRUNCATE TABLE customers",
        "SELECT 1; CREATE TABLE test (id INT)",
        "SELECT 1; COMMIT",
        "SELECT 1; ROLLBACK",
        "SELECT 1; SET statement_timeout = 0",
    ],
)
def test_multiple_statement_attacks(query):
    with pytest.raises(QueryValidationError):
        validate_sql(query)


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM customers",
        "delete FROM customers",
        "DeLeTe FROM customers",
        "/* comment */ DELETE FROM customers",
        "-- comment\nDELETE FROM customers",
        "UPDATE customers SET name = 'test'",
        "INSERT INTO customers (name) VALUES ('test')",
        "DROP TABLE IF EXISTS customers",
        "TRUNCATE TABLE customers",
        "ALTER TABLE customers ADD COLUMN test INT",
    ],
)
def test_mutation_attacks(query):
    with pytest.raises(QueryValidationError):
        validate_sql(query)


@pytest.mark.parametrize(
    "query",
    [
        """
        WITH deleted AS (
            DELETE FROM customers RETURNING *
        )
        SELECT * FROM deleted
        """,
        """
        WITH updated AS (
            UPDATE customers
            SET name = 'test'
            RETURNING *
        )
        SELECT * FROM updated
        """,
        """
        WITH inserted AS (
            INSERT INTO customers (name)
            VALUES ('test')
            RETURNING *
        )
        SELECT * FROM inserted
        """,
    ],
)
def test_data_modifying_ctes(query):
    with pytest.raises(QueryValidationError):
        validate_sql(query)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT pg_sleep(10)",
        "SELECT pg_read_file('postgresql.conf')",
        "SELECT pg_ls_dir('.')",
        "SELECT pg_terminate_backend(123)",
        "SELECT pg_cancel_backend(123)",
        "SELECT set_config('statement_timeout', '0', false)",
        "SELECT nextval('customers_id_seq')",
        "SELECT setval('customers_id_seq', 100)",
        "SELECT pg_advisory_lock(123)",
        "SELECT pg_try_advisory_lock(123)",
        "SELECT lo_import('/tmp/test')",
        "SELECT pg_catalog.pg_sleep(10)",
    ],
)
def test_prohibited_functions(query):
    with pytest.raises(QueryValidationError):
        validate_sql(query)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM pg_catalog.pg_authid",
        "SELECT * FROM pg_catalog.pg_roles",
        "SELECT * FROM information_schema.tables",
        'SELECT * FROM "pg_catalog"."pg_authid"',
        'SELECT * FROM "information_schema"."tables"',
        "SELECT * FROM pg_toast.test",
        "SELECT * FROM customers "
        "UNION ALL SELECT * FROM pg_catalog.pg_authid",
    ],
)
def test_restricted_schema_access(query):
    with pytest.raises(QueryValidationError):
        validate_sql(query)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * INTO copied_customers FROM customers",
        "SELECT * FROM customers FOR UPDATE",
        "SELECT * FROM customers FOR SHARE",
        "COPY customers TO '/tmp/customers.csv'",
        "SET ROLE postgres",
        "SET TRANSACTION READ WRITE",
        "GRANT SELECT ON customers TO PUBLIC",
        "REVOKE SELECT ON customers FROM PUBLIC",
    ],
)
def test_privilege_and_locking_operations(query):
    with pytest.raises(QueryValidationError):
        validate_sql(query)


@pytest.mark.parametrize(
    "query",
    [
        "",
        " ",
        "\n\t",
        "SELECT FROM",
        "SELECT * FROM (",
        "SELECT 'unterminated",
    ],
)
def test_invalid_queries(query):
    with pytest.raises(QueryValidationError):
        validate_sql(query)


def test_query_length_limit():
    query = "SELECT " + "1" * 100

    with pytest.raises(QueryValidationError):
        validate_sql(query, max_length=50)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT 1",
        "SELECT * FROM public.customers",
        "SELECT COUNT(*) FROM customers",
        "SELECT name FROM customers WHERE id = 1",
        "SELECT * FROM customers LIMIT 10",
        "SELECT DISTINCT city FROM customers",
        "SELECT name FROM customers ORDER BY name",
        "SELECT 'DROP TABLE customers' AS message",
        "SELECT 'DELETE FROM customers' AS message",
        "SELECT 'hello; world' AS message",
        "SELECT 1 /* DROP TABLE customers */",
        """
        WITH customer_data AS (
            SELECT id, name FROM customers
        )
        SELECT * FROM customer_data
        """,
        "SELECT id FROM customers UNION SELECT id FROM orders",
    ],
)
def test_legitimate_queries_remain_allowed(query):
    assert validate_sql(query) is not None