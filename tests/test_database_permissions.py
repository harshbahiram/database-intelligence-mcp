import pytest
from psycopg import errors


def test_reader_role_attributes(pool):
    with pool.connection() as conn:
        result = conn.execute("""
            SELECT
                rolsuper,
                rolcreatedb,
                rolcreaterole,
                rolreplication,
                rolbypassrls,
                rolinherit,
                rolcanlogin
            FROM pg_roles
            WHERE rolname = current_user
        """).fetchone()

    assert result is not None

    for attribute in (
        "rolsuper",
        "rolcreatedb",
        "rolcreaterole",
        "rolreplication",
        "rolbypassrls",
        "rolinherit",
    ):
        assert result[attribute] is False

    assert result["rolcanlogin"] is True


def test_reader_has_no_role_memberships(pool):
    with pool.connection() as conn:
        result = conn.execute("""
            SELECT COUNT(*) AS membership_count
            FROM pg_auth_members
            WHERE member = (
                SELECT oid
                FROM pg_roles
                WHERE rolname = current_user
            )
        """).fetchone()

    assert result["membership_count"] == 0


@pytest.mark.parametrize(
    ("privilege", "expected"),
    [
        ("CONNECT", True),
        ("CREATE", False),
        ("TEMPORARY", False),
    ],
)
def test_database_privileges(pool, privilege, expected):
    with pool.connection() as conn:
        result = conn.execute(
            """
            SELECT has_database_privilege(
                current_user,
                current_database(),
                %s
            ) AS allowed
            """,
            (privilege,),
        ).fetchone()

    assert result["allowed"] is expected


@pytest.mark.parametrize(
    ("privilege", "expected"),
    [
        ("USAGE", True),
        ("CREATE", False),
    ],
)
def test_schema_privileges(pool, privilege, expected):
    with pool.connection() as conn:
        result = conn.execute(
            """
            SELECT has_schema_privilege(
                current_user,
                'public',
                %s
            ) AS allowed
            """,
            (privilege,),
        ).fetchone()

    assert result["allowed"] is expected


@pytest.mark.parametrize(
    "table",
    [
        "public.customers",
        "public.products",
        "public.orders",
        "public.order_items",
    ],
)
@pytest.mark.parametrize(
    ("privilege", "expected"),
    [
        ("SELECT", True),
        ("INSERT", False),
        ("UPDATE", False),
        ("DELETE", False),
        ("TRUNCATE", False),
        ("REFERENCES", False),
        ("TRIGGER", False),
    ],
)
def test_table_privileges(pool, table, privilege, expected):
    with pool.connection() as conn:
        result = conn.execute(
            """
            SELECT has_table_privilege(
                current_user,
                %s,
                %s
            ) AS allowed
            """,
            (table, privilege),
        ).fetchone()

    assert result["allowed"] is expected


@pytest.mark.parametrize(
    ("column", "expected"),
    [
        ("id", True),
        ("username", True),
        ("email", False),
        ("password_hash", False),
        ("api_key", False),
    ],
)
def test_sensitive_column_permissions(pool, column, expected):
    with pool.connection() as conn:
        result = conn.execute(
            """
            SELECT has_column_privilege(
                current_user,
                'security_test.accounts',
                %s,
                'SELECT'
            ) AS allowed
            """,
            (column,),
        ).fetchone()

    assert result["allowed"] is expected


def test_default_transaction_is_read_only(pool):
    with pool.connection() as conn:
        result = conn.execute("""
            SELECT current_setting(
                'transaction_read_only'
            ) AS read_only
        """).fetchone()

    assert result["read_only"] == "on"


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE public.permission_test (id INTEGER)",
        "CREATE TEMP TABLE permission_test (id INTEGER)",
        "CREATE SCHEMA permission_test",
        "DELETE FROM public.customers WHERE FALSE",
        "UPDATE public.customers SET name = name WHERE FALSE",
    ],
)
def test_permissions_enforced_in_read_write_transaction(
    pool,
    statement,
):
    with pool.connection() as conn:
        with pytest.raises(errors.InsufficientPrivilege):
            with conn.transaction():
                conn.execute("SET TRANSACTION READ WRITE")
                conn.execute(statement)


def test_privilege_escalation_rejected(pool):
    with pool.connection() as conn:
        with pytest.raises(errors.InsufficientPrivilege):
            with conn.transaction():
                conn.execute("SET ROLE postgres")


@pytest.mark.parametrize(
    "column",
    ["email", "password_hash", "api_key"],
)
def test_sensitive_column_access_rejected(pool, column):
    from psycopg import sql

    statement = sql.SQL(
        "SELECT {} FROM security_test.accounts"
    ).format(sql.Identifier(column))

    with pool.connection() as conn:
        with pytest.raises(errors.InsufficientPrivilege):
            with conn.transaction():
                conn.execute(statement)


def test_permitted_column_access(pool):
    with pool.connection() as conn:
        result = conn.execute("""
            SELECT id, username
            FROM security_test.accounts
            LIMIT 1
        """).fetchone()

    assert result is not None
    assert "id" in result
    assert "username" in result


def test_lock_timeout(pool):
    with pool.connection() as conn:
        result = conn.execute("""
            SELECT current_setting(
                'lock_timeout'
            ) AS timeout
        """).fetchone()

    assert result["timeout"] == "3s"


def test_idle_transaction_timeout(pool):
    with pool.connection() as conn:
        result = conn.execute("""
            SELECT current_setting(
                'idle_in_transaction_session_timeout'
            ) AS timeout
        """).fetchone()

    assert result["timeout"] == "30s"


def test_connection_recovers_after_permission_error(pool):
    with pool.connection() as conn:
        with pytest.raises(errors.InsufficientPrivilege):
            with conn.transaction():
                conn.execute("SET ROLE postgres")

        result = conn.execute(
            "SELECT 1 AS value"
        ).fetchone()

    assert result["value"] == 1