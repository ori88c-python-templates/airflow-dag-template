"""Teardown follows the task however the task ends."""

from io import BytesIO

import pytest

from tests.log_records import read_messages
from tests.unit.lifecycle.lifecycle_manager.helpers import OpenFetchTaskRunner

_STARTED = [
    "lifecycle.task_runner.creating",
    "lifecycle.task_state.building",
    "lifecycle.resources.initializing",
    "s3.starting",
    "s3.started",
    "github.starting",
    "github.started",
]
_STOPPED = [
    "lifecycle.resources.tearing_down",
    "github.stopping",
    "github.stopped",
    "s3.stopping",
    "s3.stopped",
]


async def test_startup_precedes_the_run_and_teardown_follows_it(
    open_fetch_task_runner: OpenFetchTaskRunner,
    sink: BytesIO,
) -> None:
    """The runner runs between resource initialization and teardown, never outside."""
    async with open_fetch_task_runner() as task_runner:
        await task_runner.run()

    messages = read_messages(sink)
    assert messages[: len(_STARTED)] == _STARTED
    assert messages[-len(_STOPPED) :] == _STOPPED


async def test_teardown_runs_when_the_task_raises(
    open_fetch_task_runner: OpenFetchTaskRunner,
    sink: BytesIO,
) -> None:
    """A failing task still releases resources, and its exception still propagates."""
    with pytest.raises(RuntimeError, match="boom"):
        async with open_fetch_task_runner():
            raise RuntimeError("boom")

    assert read_messages(sink)[-len(_STOPPED) :] == _STOPPED
