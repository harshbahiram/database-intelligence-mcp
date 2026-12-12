"""Admission, deadlines and response limits for a single stdio session."""

import asyncio
from collections import deque
from collections.abc import Callable, Coroutine
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import partial, wraps
from time import monotonic
from typing import Any, cast

from mcp.server.fastmcp import Context
from pydantic import RootModel
from pydantic_core import to_json, to_jsonable_python

from database_mcp.config import Settings
from database_mcp.security.errors import ResponseBudgetExceeded, handle_tool_errors

deadline: ContextVar[tuple[float, int] | None] = ContextVar("database_deadline", default=None)


def remaining_ms(*, statement: bool = False) -> int | None:
    budget = deadline.get()
    if budget is None:
        return None
    end, statement_ms = budget
    remaining = int((end - monotonic()) * 1000)
    if remaining < 1:
        raise TimeoutError
    return min(remaining, statement_ms) if statement else remaining


def payload_size(value: Any, settings: Settings) -> int:
    """Count compact JSON incrementally, stopping before encoding an oversized leaf."""
    remaining = settings.response_max_bytes

    def charge(count: int) -> None:
        nonlocal remaining
        remaining -= count
        if remaining < 0:
            raise ResponseBudgetExceeded()

    def visit(item: Any) -> None:
        if isinstance(item, dict):
            charge(2 + max(0, len(item) - 1) + len(item))
            for key, child in item.items():
                visit(key)
                visit(child)
        elif isinstance(item, (list, tuple)):
            charge(2 + max(0, len(item) - 1))
            for child in item:
                visit(child)
        else:
            if isinstance(item, (str, bytes)) and len(item) > settings.field_max_bytes:
                raise ResponseBudgetExceeded()
            encoded = to_json(item, bytes_mode="hex", fallback=str)
            if (
                len(encoded) - 2 if encoded.startswith(b'"') else len(encoded)
            ) > settings.field_max_bytes:
                raise ResponseBudgetExceeded()
            charge(len(encoded))

    visit(value)
    return settings.response_max_bytes - remaining


@dataclass
class RequestGate:
    settings: Settings
    arrivals: deque[float] = field(default_factory=deque)
    active: set[asyncio.Task] = field(default_factory=set)

    async def run(self, operation: Callable, *, resource: bool = False):
        now = monotonic()
        while self.arrivals and self.arrivals[0] <= now - 60:
            self.arrivals.popleft()
        if len(self.arrivals) >= self.settings.requests_per_minute:
            raise RuntimeError("Session request rate limit reached.")
        if len(self.active) >= self.settings.max_in_flight:
            raise RuntimeError("Too many requests in progress.")
        self.arrivals.append(now)
        end = now + self.settings.request_timeout_seconds

        @handle_tool_errors
        def work():
            token = deadline.set((end, self.settings.db_statement_timeout))
            try:
                result = operation()
                if isinstance(result, RootModel):
                    result = result.root
                payload_size(result, self.settings)
                if resource:
                    encoded = to_json(result, bytes_mode="hex", fallback=str).decode()
                    if len(to_json(encoded)) > self.settings.response_max_bytes:
                        raise ResponseBudgetExceeded()
                    return encoded
                return to_jsonable_python(result, bytes_mode="hex", fallback=str)
            finally:
                deadline.reset(token)

        def finished(task):
            self.active.discard(task)
            if not task.cancelled():
                task.exception()

        task = asyncio.create_task(asyncio.to_thread(work))
        self.active.add(task)
        task.add_done_callback(finished)
        try:
            return await asyncio.wait_for(asyncio.shield(task), max(0, end - monotonic()))
        except TimeoutError:
            raise RuntimeError("Request exceeded its execution deadline.") from None


def database_tool[**P, T](fn: Callable[P, T]) -> Callable[P, Coroutine[Any, Any, T]]:
    @wraps(fn)
    async def bounded(*args: P.args, **kwargs: P.kwargs):
        ctx = cast(Context, kwargs["ctx"])  # FastMCP injects context by keyword.
        return await ctx.request_context.lifespan_context.gate.run(partial(fn, *args, **kwargs))

    return bounded
