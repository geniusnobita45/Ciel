"""
Ciel — Production Decorators

Minimal, clean utility decorators for execution tracing and timing.
No magic. No implicit registration. No global state mutation.
"""

from __future__ import annotations

import functools
import time
from typing import Any, Callable, TypeVar

from utils.logger import get_logger

F = TypeVar("F", bound=Callable[..., Any])


def trace_execution(component: str) -> Callable[[F], F]:
    """
    Decorator that logs structured entry/exit events for a function.

    Logs: function name, component, arguments (non-sensitive), duration_ms.
    Works with both sync and async functions.

    Args:
        component: Component name for structured log context
                   (e.g., 'core.planner', 'core.router').
    """
    logger = get_logger(component)

    def decorator(fn: F) -> F:
        if _is_coroutine_function(fn):

            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter_ns()
                logger.info(
                    "trace_enter",
                    function=fn.__name__,
                )
                try:
                    result = await fn(*args, **kwargs)
                    duration_ms = (time.perf_counter_ns() - start) // 1_000_000
                    logger.info(
                        "trace_exit",
                        function=fn.__name__,
                        duration_ms=duration_ms,
                        status="ok",
                    )
                    return result
                except Exception as e:
                    duration_ms = (time.perf_counter_ns() - start) // 1_000_000
                    logger.warning(
                        "trace_exit",
                        function=fn.__name__,
                        duration_ms=duration_ms,
                        status="error",
                        error_type=type(e).__name__,
                    )
                    raise

            return async_wrapper  # type: ignore[return-value]

        else:

            @functools.wraps(fn)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = time.perf_counter_ns()
                logger.info(
                    "trace_enter",
                    function=fn.__name__,
                )
                try:
                    result = fn(*args, **kwargs)
                    duration_ms = (time.perf_counter_ns() - start) // 1_000_000
                    logger.info(
                        "trace_exit",
                        function=fn.__name__,
                        duration_ms=duration_ms,
                        status="ok",
                    )
                    return result
                except Exception as e:
                    duration_ms = (time.perf_counter_ns() - start) // 1_000_000
                    logger.warning(
                        "trace_exit",
                        function=fn.__name__,
                        duration_ms=duration_ms,
                        status="error",
                        error_type=type(e).__name__,
                    )
                    raise

            return sync_wrapper  # type: ignore[return-value]

    return decorator


def timed(fn: F) -> F:
    """
    Decorator that measures and logs execution duration.

    Lightweight alternative to trace_execution when you only need timing.
    Works with both sync and async functions.
    """
    logger = get_logger("utils.timing")

    if _is_coroutine_function(fn):

        @functools.wraps(fn)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter_ns()
            result = await fn(*args, **kwargs)
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            logger.debug(
                "timed",
                function=fn.__name__,
                duration_ms=duration_ms,
            )
            return result

        return async_wrapper  # type: ignore[return-value]

    else:

        @functools.wraps(fn)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter_ns()
            result = fn(*args, **kwargs)
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            logger.debug(
                "timed",
                function=fn.__name__,
                duration_ms=duration_ms,
            )
            return result

        return sync_wrapper  # type: ignore[return-value]


def _is_coroutine_function(fn: Any) -> bool:
    """Check if a function is async, supporting wrapped functions."""
    import asyncio
    import inspect

    return asyncio.iscoroutinefunction(fn) or inspect.iscoroutinefunction(fn)
