"""Construction, startup and shutdown shared by every task."""

import asyncio
import sys
from collections.abc import AsyncGenerator, Awaitable, Callable, Generator
from contextlib import asynccontextmanager, contextmanager
from typing import BinaryIO, Final, Protocol

from app.config import Environment, LoggerConfig
from app.lifecycle.cancel_on_sigterm import cancel_on_sigterm
from app.logger import (
    LogManager,
    ProcessIdentity,
    add_stdlib_log_handler,
    make_asyncio_exception_handler,
    make_sys_excepthook,
)

_LIFECYCLE_LOGGER_NAME: Final = "LifecycleManager"
_ASYNCIO_LOGGER_NAME: Final = "asyncio"
_SYS_EXCEPTHOOK_LOGGER_NAME: Final = "sys.excepthook"
_STDLIB_LOGGER_NAME: Final = "stdlib"


class ReadsTaskLogging(Protocol):
    """The configuration fields the composition root reads for itself.

    Everything else on a task config is for the callbacks. The manager does not
    construct the config and does not know which resource models it carries.
    """

    ENV: Environment
    logger: LoggerConfig


class OwnsLogManager(Protocol):
    """A task state whose log manager is flushed after resource teardown.

    The attribute is read-only so a frozen dataclass satisfies the protocol.
    """

    @property
    def log_manager(self) -> LogManager:
        """The log manager built for this task."""
        ...


class LifecycleManager[ConfigT: ReadsTaskLogging, StateT: OwnsLogManager, RunnerT]:
    """Builds one task's state and yields that task's runner.

    This is the composition root shared by every task. The parts that differ — which
    config model, which clients, which services, which runner — are callbacks supplied
    by that task's lifecycle module. Nothing else in ``src/app`` calls a constructor
    for a client, a service, a task runner, or a logger. Tests may construct this
    manager and pass the callbacks.

    A class rather than a set of functions because every step wants the same
    configuration and logger. Built once per task execution, inside that task's
    ``create_*_task_runner`` context manager.
    """

    def __init__(  # noqa: PLR0913 — config, the log stream, and the four task callbacks
        self,
        config: ConfigT,
        identity: ProcessIdentity,
        *,
        stream: BinaryIO | None = None,
        build_state: Callable[[ConfigT, LogManager], StateT],
        init_resources: Callable[[StateT], Awaitable[None]],
        teardown_resources: Callable[[StateT], Awaitable[None]],
        build_runner: Callable[[StateT, LogManager], RunnerT],
    ) -> None:
        """Prepare the manager and the logging every later step reports through.

        The ``LogManager`` is built here rather than during ``create_task_runner`` because
        it is the one dependency the manager itself needs: it has to be able to log the
        construction of everything else, including the failures.

        Args:
            config: Fully validated task configuration. The caller builds it so a bad
                environment fails before anything is constructed.
            identity: Process fields for every log line. The task factory builds this
                and this manager passes it through unchanged.
            stream: Binary stream for ``LogManager``. When omitted, this manager passes
                ``sys.stdout.buffer``. ``LogManager`` does not choose a stream.
                Tests pass a buffer so they can read the run's logs. Production omits it.
            build_state: Constructs the task state with no I/O. Receives the config and
                the log manager.
            init_resources: Opens every client in startup order. Awaited after the state
                exists and before the runner is built.
            teardown_resources: Closes every client in reverse startup order. Failures
                are contained by :func:`app.lifecycle.close_resource.close_resource`.
            build_runner: Builds the task runner from the started state. It receives the
                log manager so it can take a child logger named after the runner.
        """
        self._config: Final = config
        self._build_state: Final = build_state
        self._init_resources: Final = init_resources
        self._teardown_resources: Final = teardown_resources
        self._build_runner: Final = build_runner
        self._log_manager: Final = LogManager(
            config.logger,
            identity,
            stream if stream is not None else sys.stdout.buffer,
        )
        self._logger: Final = self._log_manager.get_child_logger(_LIFECYCLE_LOGGER_NAME)

    def install_process_logging(self) -> None:
        """Install ``sys.excepthook`` and an additional stdlib handler.

        Called by the task factory before ``create_task_runner``, so an exception that
        escapes the task still reaches the hook after teardown. ``KeyboardInterrupt``
        and ``SystemExit`` keep the hook that was already installed. The stdlib handler
        is appended. Handlers already on the root, including Airflow's socket handler,
        stay, and the root level is not changed.

        Does not call ``structlog.configure()``.
        """
        previous_hook = sys.excepthook
        sys.excepthook = make_sys_excepthook(
            self._log_manager.get_child_logger(_SYS_EXCEPTHOOK_LOGGER_NAME),
            fallback=previous_hook,
        )
        add_stdlib_log_handler(self._log_manager.get_child_logger(_STDLIB_LOGGER_NAME))

    @asynccontextmanager
    async def create_task_runner(self) -> AsyncGenerator[RunnerT]:
        """Build and start everything the task needs, yield its runner, then tear it down.

        The runner is built only after ``init_resources`` returns. The state stays inside
        this method: the runner receives whatever its own callback passed it.

        Teardown runs however the block ends: a normal exit, an exception, a failed
        startup, Ctrl+C, or SIGTERM, which then surfaces as ``SystemExit(143)``. The
        asyncio exception handler and the SIGTERM handler are scoped to the block.
        ``log_manager.flush`` runs after the teardown callback, including when that
        callback raises.

        Yields:
            The runner of this task, valid until the ``async with`` block ends.

        Raises:
            RuntimeError: If entered outside an asyncio task, where there is nothing
                for SIGTERM to cancel.
        """
        self._logger.info("lifecycle.task_runner.creating")

        task = asyncio.current_task()
        if task is None:
            raise RuntimeError("create_task_runner must be entered from an asyncio task.")

        self._logger.info("lifecycle.task_state.building")
        state = self._build_state(self._config, self._log_manager)
        with (
            self._asyncio_exception_logging(task.get_loop()),
            cancel_on_sigterm(task, self._logger),
        ):
            try:
                self._logger.info("lifecycle.resources.initializing")
                await self._init_resources(state)
                yield self._build_runner(state, self._log_manager)
            finally:
                self._logger.info("lifecycle.resources.tearing_down")
                try:
                    await self._teardown_resources(state)
                finally:
                    state.log_manager.flush()

    @contextmanager
    def _asyncio_exception_logging(self, loop: asyncio.AbstractEventLoop) -> Generator[None]:
        """Route exceptions asyncio reports on ``loop`` to a child named ``asyncio``.

        The previous handler is restored only after everything inside has exited, so
        failures during teardown are still structured.

        Args:
            loop: The running loop.

        Yields:
            Control while the handler is installed.
        """
        previous_handler = loop.get_exception_handler()
        loop.set_exception_handler(
            make_asyncio_exception_handler(
                self._log_manager.get_child_logger(_ASYNCIO_LOGGER_NAME),
            )
        )
        try:
            yield
        finally:
            loop.set_exception_handler(previous_handler)
