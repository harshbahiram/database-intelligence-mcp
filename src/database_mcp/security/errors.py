import logging
from collections.abc import Callable
from functools import wraps

from psycopg import Error, errors
from psycopg_pool import PoolTimeout

logger = logging.getLogger(__name__)


class ResponseBudgetExceeded(ValueError):
    message = "Result exceeds the configured byte budget. Request fewer or smaller values."

    def __init__(self):
        super().__init__(self.message)


class DuplicateResultLabels(ValueError):
    message = "Duplicate result column names. Use unique aliases for each output column."

    def __init__(self):
        super().__init__(self.message)


class AuditScopeUnavailable(ValueError):
    message = "Schema not found or inaccessible."

    def __init__(self):
        super().__init__(self.message)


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

    if isinstance(error, errors.ProgramLimitExceeded):
        return ResponseBudgetExceeded.message

    if isinstance(error, Error):
        return "Database operation failed."

    if isinstance(error, TimeoutError):
        return "Request exceeded its execution deadline."

    if isinstance(error, ResponseBudgetExceeded):
        return ResponseBudgetExceeded.message

    if isinstance(error, DuplicateResultLabels):
        return DuplicateResultLabels.message

    if isinstance(error, AuditScopeUnavailable):
        return AuditScopeUnavailable.message

    if isinstance(error, ValueError):
        return "Invalid request parameters."

    return "An unexpected internal error occurred."


def handle_tool_errors[**P, T](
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

            raise RuntimeError(get_safe_error_message(error)) from None

    return wrapper
