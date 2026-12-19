"""Close one resource without abandoning the rest of shutdown."""

from collections.abc import Awaitable, Callable
from inspect import isawaitable

from structlog.typing import FilteringBoundLogger


async def close_resource(
    logger: FilteringBoundLogger,
    resource: str,
    close: Callable[[], Awaitable[None] | None],
) -> None:
    """Close one resource and keep shutting down if it fails.

    A synchronous ``stop`` is called directly. A coroutine ``stop`` is awaited.
    ``Exception`` is caught. ``CancelledError`` and ``KeyboardInterrupt`` are
    ``BaseException`` and still propagate.

    Args:
        logger: Logger that records a failed close.
        resource: Short name stamped on the failure log, such as ``"github"``.
        close: The resource's ``stop``, already bound. GitHub's returns a coroutine.
            S3 and DuckDB return ``None``.
    """
    try:
        result = close()
        if isawaitable(result):
            await result
    except Exception:
        logger.exception("lifecycle.resource.stop_failed", resource=resource)
