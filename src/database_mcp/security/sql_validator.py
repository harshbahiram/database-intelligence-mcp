import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel, SqlglotError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.scope import traverse_scope


class QueryValidationError(ValueError):
    """Raised when a SQL query violates validation rules."""


BLOCKED_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.TruncateTable,
    exp.Merge,
    exp.Command,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
    exp.Grant,
    exp.Revoke,
    exp.Copy,
    exp.Into,
    exp.Lock,
)

ALLOWED_FUNCTIONS = frozenset(
    {
        "COUNT",
        "SUM",
        "AVG",
        "MIN",
        "MAX",
        "ROUND",
        "ABS",
        "CEIL",
        "CEILING",
        "FLOOR",
        "LOWER",
        "UPPER",
        "LENGTH",
        "TRIM",
        "LTRIM",
        "RTRIM",
        "CONCAT",
        "COALESCE",
        "NULLIF",
        "CAST",
        "EXTRACT",
        "DATE_TRUNC",
        "TIMESTAMP_TRUNC",
        "CURRENT_DATE",
        "CURRENT_TIMESTAMP",
        "ROW_NUMBER",
        "RANK",
        "DENSE_RANK",
        "LAG",
        "LEAD",
    }
)

BLOCKED_SCHEMAS = frozenset(
    {
        "pg_catalog",
        "information_schema",
    }
)


def validate_functions(statement: exp.Query) -> None:
    for function in statement.find_all(exp.Func):
        if isinstance(function, exp.Anonymous):
            name = function.name.upper()
        else:
            name = function.sql_name().upper()

        if isinstance(function.parent, exp.Dot):
            raise QueryValidationError("Schema-qualified functions are not allowed.")

        if name not in ALLOWED_FUNCTIONS:
            raise QueryValidationError(f"Function '{name}' is not allowed.")


def validate_tables(statement: exp.Query) -> None:
    """Reject direct access to explicitly named system schemas."""

    normalized = normalize_identifiers(statement.copy(), dialect="postgres")
    cte_tables = {
        id(table)
        for scope in traverse_scope(normalized)
        for table in scope.tables
        if table.name in scope.cte_sources
    }

    for table in normalized.find_all(exp.Table):
        schema = table.db.lower()

        if schema in BLOCKED_SCHEMAS or schema.startswith("pg_"):
            raise QueryValidationError(f"Access to schema '{schema}' is not allowed.")

        if not schema and table.name.lower().startswith("pg_") and id(table) not in cte_tables:
            raise QueryValidationError("Unqualified system relations are not allowed.")

        if table.catalog:
            raise QueryValidationError("Cross-database references are not allowed.")


def validate_sql(
    query: str,
    max_length: int = 10000,
) -> exp.Query:
    """Parse and validate a single read-only PostgreSQL query."""
    if not query.strip():
        raise QueryValidationError("SQL query cannot be empty.")

    if len(query) > max_length:
        raise QueryValidationError(f"SQL query exceeds the maximum length of {max_length}.")

    try:
        statements = sqlglot.parse(
            query,
            read="postgres",
            error_level=ErrorLevel.RAISE,
        )
    except SqlglotError as exc:
        raise QueryValidationError("Invalid SQL syntax.") from exc

    if len(statements) != 1:
        raise QueryValidationError("Only one SQL statement is allowed.")

    statement = statements[0]

    if not isinstance(statement, exp.Query):
        raise QueryValidationError("Only read-only SELECT queries are allowed.")

    for node in statement.walk():
        if isinstance(node, exp.ObjectIdentifier) or (
            isinstance(node, exp.DataType) and node.this == exp.DataType.Type.USERDEFINED
        ):
            raise QueryValidationError("Catalog and custom type casts are not allowed.")

        if isinstance(node, BLOCKED_EXPRESSIONS):
            raise QueryValidationError(f"Prohibited SQL operation: {type(node).__name__}.")

    validate_functions(statement)
    validate_tables(statement)

    return statement
