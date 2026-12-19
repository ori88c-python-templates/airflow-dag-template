"""Composition root for the GitHub-issues fetch task."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any, BinaryIO, Final

from githubkit import GitHub

from app.clients import GithubClient, S3Api, S3Client
from app.config.github_issues import FETCH_AIRFLOW_TASK_ID, GITHUB_ISSUES_DAG_ID, FetchTaskConfig
from app.lifecycle.close_resource import close_resource
from app.lifecycle.lifecycle_manager import LifecycleManager
from app.logger import LogManager, ProcessIdentity
from app.services import GithubAdapter, IssueCsvWriter, RawObjectUploader
from app.state.github_issues import FetchTaskClients, FetchTaskServices, FetchTaskState
from app.task_runner.github_issues import FetchTaskRunner

_S3_CLIENT_LOGGER_NAME: Final = "S3Client"
_GITHUB_CLIENT_LOGGER_NAME: Final = "GithubClient"
_GITHUB_ADAPTER_LOGGER_NAME: Final = "GithubAdapter"
_ISSUE_CSV_WRITER_LOGGER_NAME: Final = "IssueCsvWriter"
_RAW_OBJECT_UPLOADER_LOGGER_NAME: Final = "RawObjectUploader"
_FETCH_TASK_RUNNER_LOGGER_NAME: Final = "FetchTaskRunner"
_LIFECYCLE_LOGGER_NAME: Final = "LifecycleManager"


def _build_fetch_task_state(
    config: FetchTaskConfig,
    log_manager: LogManager,
    *,
    dag_run_id: str,
    github: GitHub[Any] | None,
    s3: S3Api | None,
) -> FetchTaskState:
    """Construct the fetch task's clients and services. Does not connect.

    Args:
        config: Validated fetch configuration.
        log_manager: Source of the child loggers each component receives.
        dag_run_id: Airflow DagRun id used as the raw object's key suffix.
        github: Pre-built SDK. ``None`` means the client builds its own.
        s3: Pre-built boto3 client. ``None`` means the client builds its own.

    Returns:
        The assembled state, with neither client opened.
    """
    clients = FetchTaskClients(
        s3=S3Client(
            config.object_storage,
            log_manager.get_child_logger(_S3_CLIENT_LOGGER_NAME),
            s3=s3,
        ),
        github=GithubClient(
            config.github_issues,
            log_manager.get_child_logger(_GITHUB_CLIENT_LOGGER_NAME),
            github=github,
        ),
    )
    services = FetchTaskServices(
        github_adapter=GithubAdapter(
            clients.github,
            config.github_issues,
            log_manager.get_child_logger(_GITHUB_ADAPTER_LOGGER_NAME),
        ),
        issue_csv_writer=IssueCsvWriter(
            config.github_issues.TEMP_PATH,
            log_manager.get_child_logger(_ISSUE_CSV_WRITER_LOGGER_NAME),
        ),
        raw_object_uploader=RawObjectUploader(
            clients.s3,
            config.object_storage,
            config.github_issues,
            dag_run_id,
            log_manager.get_child_logger(_RAW_OBJECT_UPLOADER_LOGGER_NAME),
        ),
    )
    return FetchTaskState(clients=clients, services=services, log_manager=log_manager)


async def _init_fetch_task_resources(state: FetchTaskState) -> None:
    """Open the fetch task's clients in ``FetchTaskClients`` field order.

    Args:
        state: The state whose clients are being opened.
    """
    state.clients.s3.start()
    await state.clients.github.start()


async def _teardown_fetch_task_resources(state: FetchTaskState) -> None:
    """Close the fetch task's clients in reverse startup order.

    A failed close is logged and does not skip the log-manager flush, which the
    shared manager runs after this callback returns.

    Args:
        state: The state being torn down.
    """
    await close_resource(
        state.log_manager.get_child_logger(_LIFECYCLE_LOGGER_NAME),
        "github",
        state.clients.github.stop,
    )
    await close_resource(
        state.log_manager.get_child_logger(_LIFECYCLE_LOGGER_NAME),
        "s3",
        state.clients.s3.stop,
    )


def _build_fetch_task_runner(state: FetchTaskState, log_manager: LogManager) -> FetchTaskRunner:
    """Build the runner from the started services.

    Args:
        state: The state whose services the runner may call.
        log_manager: Source of the runner's child logger.

    Returns:
        The fetch runner. It does not receive the clients.
    """
    return FetchTaskRunner(
        state.services,
        log_manager.get_child_logger(_FETCH_TASK_RUNNER_LOGGER_NAME),
    )


@asynccontextmanager
async def create_fetch_task_runner(  # noqa: PLR0913 — run id plus the existing factory seams
    *,
    dag_run_id: str,
    config: FetchTaskConfig | None = None,
    stream: BinaryIO | None = None,
    github: GitHub[Any] | None = None,
    s3: S3Api | None = None,
    install_process_logging: bool = True,
) -> AsyncGenerator[FetchTaskRunner]:
    """Start the fetch task's resources, yield its runner, and tear them down.

    The DAG task reads the DagRun id from ``get_current_context()`` and passes it here.
    Tests pass the same keyword. A blank id fails before configuration is read and
    before any client starts.

    Args:
        dag_run_id: Airflow DagRun id. It becomes the raw object's key suffix.
        config: Validated configuration. Omitted in production, where the process
            environment and ``.env`` are read.
        stream: Binary stream for ``LogManager``. Defaults to stdout.
        github: Pre-built SDK. Production leaves this unset. The client is still
            constructed here, with this task's child logger.
        s3: Pre-built boto3 client. Production leaves this unset. The client is still
            constructed here, with this task's child logger.
        install_process_logging: When true, install ``sys.excepthook`` and the
            additive stdlib handler before the context. Does not remove handlers
            already on the root.

    Yields:
        The fetch runner, valid until the block ends.

    Raises:
        ValueError: If ``dag_run_id`` is empty or whitespace.
    """
    if dag_run_id.strip() == "":
        raise ValueError("dag_run_id is required.")
    # Settings are read from the environment. The required fields are not constructor
    # arguments pyright can see.
    task_config = config if config is not None else FetchTaskConfig()  # pyright: ignore[reportCallIssue]

    def build_state(built_config: FetchTaskConfig, log_manager: LogManager) -> FetchTaskState:
        """Close over the test doubles while matching the manager's callback.

        Args:
            built_config: The config the manager was given.
            log_manager: The manager's log manager.

        Returns:
            The fetch task state, with no connection opened yet.
        """
        return _build_fetch_task_state(
            built_config,
            log_manager,
            dag_run_id=dag_run_id,
            github=github,
            s3=s3,
        )

    manager = LifecycleManager(
        task_config,
        ProcessIdentity(
            env=task_config.ENV,
            dag_id=GITHUB_ISSUES_DAG_ID,
            airflow_task=FETCH_AIRFLOW_TASK_ID,
        ),
        stream=stream,
        build_state=build_state,
        init_resources=_init_fetch_task_resources,
        teardown_resources=_teardown_fetch_task_resources,
        build_runner=_build_fetch_task_runner,
    )
    if install_process_logging:
        manager.install_process_logging()
    async with manager.create_task_runner() as task_runner:
        yield task_runner
