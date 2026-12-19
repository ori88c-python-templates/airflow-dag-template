"""The yielded runner is the fetch runner, and an empty run emits no runner log."""

from io import BytesIO

from app.task_runner.github_issues import FetchTaskRunner
from tests.log_records import read_messages, read_records
from tests.unit.lifecycle.lifecycle_manager.helpers import OpenFetchTaskRunner


async def test_yielded_runner_is_the_fetch_runner_and_run_is_silent(
    open_fetch_task_runner: OpenFetchTaskRunner,
    sink: BytesIO,
) -> None:
    """The context yields ``FetchTaskRunner``, whose empty ``run`` writes nothing.

    Client records in the same buffer show the child loggers share the manager's
    stream. The runner is given a child of that same manager and does not log until
    its workflow is added.
    """
    async with open_fetch_task_runner() as task_runner:
        assert isinstance(task_runner, FetchTaskRunner)
        await task_runner.run()

    contexts = {record["context"] for record in read_records(sink)}
    assert {"LifecycleManager", "GithubClient"} <= contexts
    assert "FetchTaskRunner" not in contexts
    assert "task_runner.run.started" not in read_messages(sink)
