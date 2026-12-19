"""A failed close is logged, and the log manager is still flushed."""

from dataclasses import replace
from io import BytesIO
from pathlib import Path

from app.clients import DuckDbClient, S3Client
from app.config.github_issues import (
    AGGREGATE_AIRFLOW_TASK_ID,
    GITHUB_ISSUES_DAG_ID,
    AggregateTaskConfig,
)
from app.lifecycle import LifecycleManager, close_resource
from app.logger import LogManager, ProcessIdentity
from app.services import (
    IssueDailyStats,
    IssueWorkspace,
    ProcessedObjectUploader,
    RawCsvDownloader,
)
from app.state.github_issues import (
    AggregateTaskClients,
    AggregateTaskServices,
    AggregateTaskState,
)
from app.task_runner.github_issues import AggregateTaskRunner
from tests.load_task_config import fetch_settings_env, load_aggregate_task_config
from tests.log_records import read_records

_STOP_FAILED = "lifecycle.resource.stop_failed"


class _FlushRecordingStream(BytesIO):
    """Buffer that records whether shutdown flushed it."""

    def __init__(self) -> None:
        """Start empty, with flush not yet observed."""
        super().__init__()
        self.flushed = False

    def flush(self) -> None:
        """Record that shutdown reached the log flush, then flush the buffer."""
        self.flushed = True
        super().flush()


class _Idle:
    """Object stored on ``S3Client`` and never called."""

    def head_bucket(self, **_kwargs: object) -> None:
        """Accept a head this test does not perform.

        Args:
            **_kwargs: Boto3 arguments. Ignored.
        """

    def create_bucket(self, **_kwargs: object) -> None:
        """Accept a create this test does not perform.

        Args:
            **_kwargs: Boto3 arguments. Ignored.
        """

    def upload_file(self, filename: str, bucket: str, key: str) -> None:
        """Accept an upload this test does not perform.

        Args:
            filename: Ignored.
            bucket: Ignored.
            key: Ignored.
        """
        del filename, bucket, key

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        """Accept a download this test does not perform.

        Args:
            bucket: Ignored.
            key: Ignored.
            filename: Ignored.
        """
        del bucket, key, filename

    def close(self) -> None:
        """Accept a close this test does not perform."""


class _IdleConnection:
    """Connection stored on ``DuckDbClient`` and never called."""

    def close(self) -> None:
        """Accept a close that this test does not perform."""


async def _stop_that_fails() -> None:
    """Fail the way a client ``stop`` can fail.

    Raises:
        RuntimeError: Always, so the close is recorded and shutdown continues.
    """
    raise RuntimeError("boom")


def _build_state(config: AggregateTaskConfig, log_manager: LogManager) -> AggregateTaskState:
    """Build an aggregate state whose clients are not started.

    The test never calls ``run``. Teardown closes a stand-in instead of these clients.

    Args:
        config: Supplies the temp directory and the processed bucket name.
        log_manager: The manager's logger, also stored on the state for the flush.

    Returns:
        Aggregate state bound to ``log_manager``.
    """
    logger = log_manager.get_child_logger("unused")
    s3 = S3Client(config.object_storage, logger, s3=_Idle())
    duckdb = DuckDbClient(logger, connection=_IdleConnection())  # pyright: ignore[reportArgumentType]
    workspace = IssueWorkspace(config.github_issues.TEMP_PATH, logger)
    return AggregateTaskState(
        clients=AggregateTaskClients(s3=s3, duckdb=duckdb),
        services=AggregateTaskServices(
            issue_workspace=workspace,
            raw_csv_downloader=RawCsvDownloader(s3, workspace, logger),
            issue_daily_stats=IssueDailyStats(duckdb, workspace, logger),
            processed_object_uploader=ProcessedObjectUploader(
                s3,
                config.object_storage.PROCESSED_BUCKET,
                logger,
            ),
        ),
        log_manager=log_manager,
    )


async def _init_nothing(_state: AggregateTaskState) -> None:
    """Open nothing.

    Args:
        _state: Unused. The aggregate task has no clients in this test.
    """


async def _teardown_failing_github(state: AggregateTaskState) -> None:
    """Close a stand-in GitHub client whose ``stop`` raises.

    Args:
        state: Supplies the logger the failure record is written through.
    """
    await close_resource(
        state.log_manager.get_child_logger("LifecycleManager"),
        "github",
        _stop_that_fails,
    )


def _build_runner(state: AggregateTaskState, log_manager: LogManager) -> AggregateTaskRunner:
    """Build the aggregate runner from the empty services.

    Args:
        state: The state whose services the runner receives.
        log_manager: Source of the runner's child logger.

    Returns:
        An aggregate runner that the test does not call.
    """
    return AggregateTaskRunner(
        state.services,
        log_manager.get_child_logger("AggregateTaskRunner"),
    )


async def test_failed_close_is_logged_and_shutdown_flushes(
    tmp_path: Path,
    process_identity: ProcessIdentity,
) -> None:
    """A raising ``stop`` is logged, teardown does not raise, and the stream is flushed.

    Args:
        tmp_path: Directory whose env file keeps the test off a developer's ``.env``.
        process_identity: Shared identity. This test stamps the aggregate task's real ids on it.
    """
    sink = _FlushRecordingStream()
    env_file = tmp_path / "settings.env"
    env_file.write_text(fetch_settings_env("ENV=dev"), encoding="utf-8")
    config = load_aggregate_task_config(env_file)
    manager = LifecycleManager(
        config,
        replace(
            process_identity,
            env=config.ENV,
            dag_id=GITHUB_ISSUES_DAG_ID,
            airflow_task=AGGREGATE_AIRFLOW_TASK_ID,
        ),
        stream=sink,
        build_state=_build_state,
        init_resources=_init_nothing,
        teardown_resources=_teardown_failing_github,
        build_runner=_build_runner,
    )

    async with manager.create_task_runner():
        pass

    stop_failed_records = [record for record in read_records(sink) if record["msg"] == _STOP_FAILED]
    assert len(stop_failed_records) == 1
    (stop_failed_record,) = stop_failed_records
    assert stop_failed_record["resource"] == "github"
    assert "RuntimeError: boom" in stop_failed_record["exception"]
    assert sink.flushed
