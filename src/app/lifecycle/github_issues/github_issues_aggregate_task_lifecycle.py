"""Composition root for the GitHub-issues aggregate task."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import BinaryIO, Final

import duckdb

from app.clients import DuckDbClient, S3Api, S3Client
from app.config.github_issues import (
    AGGREGATE_AIRFLOW_TASK_ID,
    GITHUB_ISSUES_DAG_ID,
    AggregateTaskConfig,
)
from app.lifecycle.close_resource import close_resource
from app.lifecycle.lifecycle_manager import LifecycleManager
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

_S3_CLIENT_LOGGER_NAME: Final = "S3Client"
_DUCKDB_CLIENT_LOGGER_NAME: Final = "DuckDbClient"
_ISSUE_WORKSPACE_LOGGER_NAME: Final = "IssueWorkspace"
_RAW_CSV_DOWNLOADER_LOGGER_NAME: Final = "RawCsvDownloader"
_ISSUE_DAILY_STATS_LOGGER_NAME: Final = "IssueDailyStats"
_PROCESSED_OBJECT_UPLOADER_LOGGER_NAME: Final = "ProcessedObjectUploader"
_AGGREGATE_TASK_RUNNER_LOGGER_NAME: Final = "AggregateTaskRunner"
_LIFECYCLE_LOGGER_NAME: Final = "LifecycleManager"


def _build_aggregate_task_state(
    config: AggregateTaskConfig,
    log_manager: LogManager,
    *,
    s3: S3Api | None,
    duckdb_connection: duckdb.DuckDBPyConnection | None,
) -> AggregateTaskState:
    """Construct the aggregate task's clients and services. Does not connect.

    Args:
        config: Validated aggregate configuration.
        log_manager: Source of the child loggers each component receives.
        s3: Pre-built boto3 client. ``None`` means the client builds its own.
        duckdb_connection: Pre-built DuckDB connection. ``None`` means the client
            opens an in-memory one.

    Returns:
        The assembled state, with neither client opened.
    """
    clients = AggregateTaskClients(
        s3=S3Client(
            config.object_storage,
            log_manager.get_child_logger(_S3_CLIENT_LOGGER_NAME),
            s3=s3,
        ),
        duckdb=DuckDbClient(
            log_manager.get_child_logger(_DUCKDB_CLIENT_LOGGER_NAME),
            connection=duckdb_connection,
        ),
    )
    workspace = IssueWorkspace(
        config.github_issues.TEMP_PATH,
        log_manager.get_child_logger(_ISSUE_WORKSPACE_LOGGER_NAME),
    )
    services = AggregateTaskServices(
        issue_workspace=workspace,
        raw_csv_downloader=RawCsvDownloader(
            clients.s3,
            workspace,
            log_manager.get_child_logger(_RAW_CSV_DOWNLOADER_LOGGER_NAME),
        ),
        issue_daily_stats=IssueDailyStats(
            clients.duckdb,
            workspace,
            log_manager.get_child_logger(_ISSUE_DAILY_STATS_LOGGER_NAME),
        ),
        processed_object_uploader=ProcessedObjectUploader(
            clients.s3,
            config.object_storage.PROCESSED_BUCKET,
            log_manager.get_child_logger(_PROCESSED_OBJECT_UPLOADER_LOGGER_NAME),
        ),
    )
    return AggregateTaskState(clients=clients, services=services, log_manager=log_manager)


async def _init_aggregate_task_resources(state: AggregateTaskState) -> None:
    """Open the aggregate task's clients in field order.

    Args:
        state: The state whose clients are being opened.
    """
    state.clients.s3.start()
    state.clients.duckdb.start()


async def _teardown_aggregate_task_resources(state: AggregateTaskState) -> None:
    """Close the aggregate task's clients in reverse startup order.

    A failed close is logged and does not skip the log-manager flush, which the
    shared manager runs after this callback returns.

    Args:
        state: The state being torn down.
    """
    await close_resource(
        state.log_manager.get_child_logger(_LIFECYCLE_LOGGER_NAME),
        "duckdb",
        state.clients.duckdb.stop,
    )
    await close_resource(
        state.log_manager.get_child_logger(_LIFECYCLE_LOGGER_NAME),
        "s3",
        state.clients.s3.stop,
    )


def _build_aggregate_task_runner(
    state: AggregateTaskState,
    log_manager: LogManager,
) -> AggregateTaskRunner:
    """Build the runner from the started services.

    Args:
        state: The state whose services the runner may call.
        log_manager: Source of the runner's child logger.

    Returns:
        The aggregate runner. It does not receive the clients.
    """
    return AggregateTaskRunner(
        state.services,
        log_manager.get_child_logger(_AGGREGATE_TASK_RUNNER_LOGGER_NAME),
    )


@asynccontextmanager
async def create_aggregate_task_runner(
    *,
    config: AggregateTaskConfig | None = None,
    stream: BinaryIO | None = None,
    s3: S3Api | None = None,
    duckdb_connection: duckdb.DuckDBPyConnection | None = None,
    install_process_logging: bool = True,
) -> AsyncGenerator[AggregateTaskRunner]:
    """Start the aggregate task's resources, yield its runner, and tear them down.

    A DAG task calls this with no arguments. Tests pass a config built from a temp
    env file, a log buffer, a boto3 double, and a DuckDB connection. They pass
    ``install_process_logging=False`` so the test process keeps its own hooks.

    Args:
        config: Validated configuration. Omitted in production, where the process
            environment and ``.env`` are read.
        stream: Binary stream for ``LogManager``. Defaults to stdout.
        s3: Pre-built boto3 client. Production leaves this unset. The client is still
            constructed here, with this task's child logger.
        duckdb_connection: Pre-built DuckDB connection. Production leaves this unset.
            ``stop`` does not close an injected connection.
        install_process_logging: When true, install ``sys.excepthook`` and the
            additive stdlib handler before the context. Does not remove handlers
            already on the root.

    Yields:
        The aggregate runner, valid until the block ends.
    """
    # Settings are read from the environment. The required fields are not constructor
    # arguments pyright can see.
    task_config = config if config is not None else AggregateTaskConfig()  # pyright: ignore[reportCallIssue]

    def build_state(
        built_config: AggregateTaskConfig,
        log_manager: LogManager,
    ) -> AggregateTaskState:
        """Close over the test doubles while matching the manager's callback.

        Args:
            built_config: The config the manager was given.
            log_manager: The manager's log manager.

        Returns:
            The aggregate task state, with no connection opened yet.
        """
        return _build_aggregate_task_state(
            built_config,
            log_manager,
            s3=s3,
            duckdb_connection=duckdb_connection,
        )

    manager = LifecycleManager(
        task_config,
        ProcessIdentity(
            env=task_config.ENV,
            dag_id=GITHUB_ISSUES_DAG_ID,
            airflow_task=AGGREGATE_AIRFLOW_TASK_ID,
        ),
        stream=stream,
        build_state=build_state,
        init_resources=_init_aggregate_task_resources,
        teardown_resources=_teardown_aggregate_task_resources,
        build_runner=_build_aggregate_task_runner,
    )
    if install_process_logging:
        manager.install_process_logging()
    async with manager.create_task_runner() as task_runner:
        yield task_runner
