"""The aggregate runner orders its services and does not log itself."""

from io import BytesIO
from pathlib import Path

from app.logger import LogManager
from app.models import StoredObject
from app.state.github_issues import AggregateTaskServices
from app.task_runner.github_issues import AggregateTaskRunner
from tests.log_records import read_records

_RAW: StoredObject = {
    "bucket": "github-raw",
    "key": "issues/apache-airflow/manual__2026-12-03T00-00-00.csv",
}
_PROCESSED: StoredObject = {
    "bucket": "github-processed",
    "key": "issue-daily-stats/apache-airflow/manual__2026-12-03T00-00-00.csv",
}


class _Workspace:
    """Records that the runner cleared the workspace."""

    def __init__(self) -> None:
        """Start with clear not yet called."""
        self.cleared = False

    def clear(self) -> None:
        """Record the call."""
        self.cleared = True


class _Downloader:
    """Returns a stand-in path and does not touch the disk."""

    def download(self, _raw_object: StoredObject) -> Path:
        """Return the path the statistics step would read.

        Args:
            _raw_object: Ignored.

        Returns:
            A path that is not opened.
        """
        return Path("raw_issues.csv")


class _Stats:
    """Returns a stand-in output path."""

    def aggregate(self, _source: Path) -> Path:
        """Return the path the uploader would send.

        Args:
            _source: Ignored.

        Returns:
            A path that is not opened.
        """
        return Path("daily_stats.csv")


class _Uploader:
    """Returns the processed location."""

    def upload(self, _path: Path, _raw_object: StoredObject) -> StoredObject:
        """Return a fixed processed location.

        Args:
            _path: Ignored.
            _raw_object: Ignored.

        Returns:
            The processed bucket and key.
        """
        return _PROCESSED


async def test_run_orders_services_and_does_not_log(
    log_manager: LogManager,
    sink: BytesIO,
) -> None:
    """``run`` clears, downloads, aggregates, uploads, and the runner writes nothing."""
    workspace = _Workspace()
    task_runner = AggregateTaskRunner(
        AggregateTaskServices(
            issue_workspace=workspace,  # pyright: ignore[reportArgumentType]
            raw_csv_downloader=_Downloader(),  # pyright: ignore[reportArgumentType]
            issue_daily_stats=_Stats(),  # pyright: ignore[reportArgumentType]
            processed_object_uploader=_Uploader(),  # pyright: ignore[reportArgumentType]
        ),
        log_manager.get_child_logger("AggregateTaskRunner"),
    )

    stored = await task_runner.run(_RAW)

    assert workspace.cleared
    assert stored == _PROCESSED
    assert read_records(sink) == []
