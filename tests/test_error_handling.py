import inspect
import logging

import pytest
from psycopg import OperationalError, errors
from psycopg_pool import PoolTimeout

from database_mcp.security.errors import (
    get_safe_error_message,
    handle_tool_errors,
)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (
            errors.QueryCanceled("sensitive query"),
            "Database query was canceled or exceeded its execution timeout.",
        ),
        (
            errors.LockNotAvailable("internal lock details"),
            "Database operation exceeded its lock timeout.",
        ),
        (
            errors.InsufficientPrivilege("private table"),
            "Insufficient database permissions.",
        ),
        (
            errors.ReadOnlySqlTransaction("internal SQL"),
            "Operation is prohibited in read-only mode.",
        ),
        (
            errors.UndefinedTable("secret_table"),
            "Requested database table does not exist or is inaccessible.",
        ),
        (
            errors.UndefinedColumn("secret_column"),
            "Requested database column does not exist or is inaccessible.",
        ),
        (
            PoolTimeout("internal connection details"),
            "Database connection is temporarily unavailable.",
        ),
        (
            errors.ConnectionException("private host"),
            "Database connection is temporarily unavailable.",
        ),
        (
            OperationalError("password=secret"),
            "Database operation failed.",
        ),
        (
            ValueError("sensitive input"),
            "Invalid request parameters.",
        ),
        (
            RuntimeError("internal implementation details"),
            "An unexpected internal error occurred.",
        ),
    ],
)
def test_safe_error_classification(error, expected):
    assert get_safe_error_message(error) == expected


@pytest.mark.parametrize(
    "secret",
    [
        "password=secret123",
        "postgresql://admin:secret@localhost/db",
        "SELECT password_hash FROM accounts",
        "api_key=private_key",
        "D:/private/config.py",
        "192.168.1.100",
        "private_database_name",
        "private_customer_email@example.com",
    ],
)
def test_sensitive_error_details_are_hidden(secret):
    @handle_tool_errors
    def failing_tool():
        raise RuntimeError(secret)

    with pytest.raises(RuntimeError) as result:
        failing_tool()

    assert secret not in str(result.value)
    assert result.value.__suppress_context__ is True


def test_successful_result_is_preserved():
    @handle_tool_errors
    def successful_tool():
        return {"status": "success"}

    assert successful_tool() == {"status": "success"}


def test_positional_arguments_are_preserved():
    @handle_tool_errors
    def add(first, second):
        return first + second

    assert add(10, 20) == 30


def test_keyword_arguments_are_preserved():
    @handle_tool_errors
    def multiply(first, second=2):
        return first * second

    assert multiply(first=5, second=3) == 15


def test_default_arguments_are_preserved():
    @handle_tool_errors
    def multiply(first, second=2):
        return first * second

    assert multiply(5) == 10


def test_function_name_is_preserved():
    @handle_tool_errors
    def sample_tool():
        return True

    assert sample_tool.__name__ == "sample_tool"


def test_function_docstring_is_preserved():
    @handle_tool_errors
    def sample_tool():
        """Example tool documentation."""
        return True

    assert sample_tool.__doc__ == "Example tool documentation."


def test_function_signature_is_preserved():
    def sample_tool(table: str, limit: int = 10) -> dict:
        return {"table": table, "limit": limit}

    protected_tool = handle_tool_errors(sample_tool)

    assert inspect.signature(protected_tool) == inspect.signature(
        sample_tool
    )


def test_safe_logging(caplog):
    @handle_tool_errors
    def failing_tool():
        raise RuntimeError("password=secret123")

    with caplog.at_level(logging.WARNING):
        with pytest.raises(RuntimeError):
            failing_tool()

    assert "failing_tool" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "secret123" not in caplog.text


def test_successful_operation_does_not_log_warning(caplog):
    @handle_tool_errors
    def successful_tool():
        return True

    with caplog.at_level(logging.WARNING):
        assert successful_tool() is True

    assert not caplog.records


def test_database_permission_error():
    @handle_tool_errors
    def restricted_tool():
        raise errors.InsufficientPrivilege("private_table")

    with pytest.raises(
        RuntimeError,
        match="Insufficient database permissions",
    ):
        restricted_tool()


def test_database_timeout_error():
    @handle_tool_errors
    def slow_tool():
        raise errors.QueryCanceled("private SQL statement")

    with pytest.raises(
        RuntimeError,
        match="execution timeout",
    ):
        slow_tool()


def test_connection_pool_timeout():
    @handle_tool_errors
    def unavailable_tool():
        raise PoolTimeout("internal connection details")

    with pytest.raises(
        RuntimeError,
        match="Database connection is temporarily unavailable",
    ):
        unavailable_tool()


def test_invalid_request_error():
    @handle_tool_errors
    def invalid_tool():
        raise ValueError("sensitive user input")

    with pytest.raises(
        RuntimeError,
        match="Invalid request parameters",
    ):
        invalid_tool()


def test_keyboard_interrupt_is_not_suppressed():
    @handle_tool_errors
    def interrupted_tool():
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        interrupted_tool()


def test_system_exit_is_not_suppressed():
    @handle_tool_errors
    def exiting_tool():
        raise SystemExit

    with pytest.raises(SystemExit):
        exiting_tool()