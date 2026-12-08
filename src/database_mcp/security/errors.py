import logging
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec, TypeVar

from psycopg import Error, errors
from psycopg_pool import PoolTimeout

logger = logging.getLogger(__name__)

P = ParamSpec("P")
T = TypeVar("T")


def get_safe_error_message(error: Exception) -> str:
    """Return a client-safe error message."""

    if isinstance(error, errors.QueryCanceled):
        return "Database query was canceled or exceeded its execution timeout."

    if isinstance(error, errors.LockNotAvailable):
        return "Database operation exceeded its lock timeout."

    if isinstance(error, errors.InsufficientPrivilege):
        return "Insufficient database permissions."

    if isinstance(error, errors.ReadOnlySqlTransaction):
        return "Operation is prohibited in read-only mode."

    if isinstance(error, errors.UndefinedTable):
        return "Requested database table does not exist or is inaccessible."

    if isinstance(error, errors.UndefinedColumn):
        return "Requested database column does not exist or is inaccessible."

    if isinstance(error, (PoolTimeout, errors.ConnectionException)):
        return "Database connection is temporarily unavailable."

    if isinstance(error, Error):
        return "Database operation failed."

    if isinstance(error, ValueError):
        return "Invalid request parameters."

    return "An unexpected internal error occurred."


def handle_tool_errors(
    function: Callable[P, T],
) -> Callable[P, T]:
    """Prevent internal exception details from reaching MCP clients."""

    @wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return function(*args, **kwargs)

        except Exception as error:
            logger.warning(
                "Tool operation failed: tool=%s error_type=%s",
                function.__name__,
                type(error).__name__,
            )

            raise RuntimeError(
                get_safe_error_message(error)
            ) from None

    return wrapper