"""Composition root for the create-buckets task."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import BinaryIO, Final

from app.clients import S3Api, S3Client
from app.config.github_issues import (
    CREATE_BUCKETS_AIRFLOW_TASK_ID,
    GITHUB_ISSUES_DAG_ID,
    CreateBucketsTaskConfig,
)
from app.lifecycle.close_resource import close_resource
from app.lifecycle.lifecycle_manager import LifecycleManager
from app.logger import LogManager, ProcessIdentity
from app.services import BucketEnsurer
from app.state.github_issues import (
    CreateBucketsTaskClients,
    CreateBucketsTaskServices,
    CreateBucketsTaskState,
)
from app.task_runner.github_issues import CreateBucketsTaskRunner

_S3_CLIENT_LOGGER_NAME: Final = "S3Client"
_BUCKET_ENSURER_LOGGER_NAME: Final = "BucketEnsurer"
_CREATE_BUCKETS_TASK_RUNNER_LOGGER_NAME: Final = "CreateBucketsTaskRunner"
_LIFECYCLE_LOGGER_NAME: Final = "LifecycleManager"


def _build_create_buckets_task_state(
    config: CreateBucketsTaskConfig,
    log_manager: LogManager,
    *,
    s3: S3Api | None,
) -> CreateBucketsTaskState:
    """Construct the create-buckets task's clients and services. Does not connect.

    Args:
        config: Validated create-buckets configuration.
        log_manager: Source of the child loggers each component receives.
        s3: Pre-built boto3 client. ``None`` means the client builds its own.

    Returns:
        The assembled state, with the S3 client unopened.
    """
    clients = CreateBucketsTaskClients(
        s3=S3Client(
            config.object_storage,
            log_manager.get_child_logger(_S3_CLIENT_LOGGER_NAME),
            s3=s3,
        ),
    )
    services = CreateBucketsTaskServices(
        bucket_ensurer=BucketEnsurer(
            clients.s3,
            config.object_storage.RAW_BUCKET,
            config.object_storage.PROCESSED_BUCKET,
            log_manager.get_child_logger(_BUCKET_ENSURER_LOGGER_NAME),
        ),
    )
    return CreateBucketsTaskState(clients=clients, services=services, log_manager=log_manager)


async def _init_create_buckets_task_resources(state: CreateBucketsTaskState) -> None:
    """Open the create-buckets task's clients in field order.

    Args:
        state: The state whose clients are being opened.
    """
    state.clients.s3.start()


async def _teardown_create_buckets_task_resources(state: CreateBucketsTaskState) -> None:
    """Close the create-buckets task's clients in reverse startup order.

    A failed close is logged and does not skip the log-manager flush, which the
    shared manager runs after this callback returns.

    Args:
        state: The state being torn down.
    """
    await close_resource(
        state.log_manager.get_child_logger(_LIFECYCLE_LOGGER_NAME),
        "s3",
        state.clients.s3.stop,
    )


def _build_create_buckets_task_runner(
    state: CreateBucketsTaskState,
    log_manager: LogManager,
) -> CreateBucketsTaskRunner:
    """Build the runner from the started services.

    Args:
        state: The state whose services the runner may call.
        log_manager: Source of the runner's child logger.

    Returns:
        The create-buckets runner. It does not receive the clients.
    """
    return CreateBucketsTaskRunner(
        state.services,
        log_manager.get_child_logger(_CREATE_BUCKETS_TASK_RUNNER_LOGGER_NAME),
    )


@asynccontextmanager
async def create_buckets_task_runner(
    *,
    config: CreateBucketsTaskConfig | None = None,
    stream: BinaryIO | None = None,
    s3: S3Api | None = None,
    install_process_logging: bool = True,
) -> AsyncGenerator[CreateBucketsTaskRunner]:
    """Start the create-buckets task's resources, yield its runner, and tear them down.

    A DAG task calls this with no arguments. Tests pass a config built from a temp
    env file, a log buffer, and a boto3 double. They pass
    ``install_process_logging=False`` so the test process keeps its own hooks.

    Args:
        config: Validated configuration. Omitted in production, where the process
            environment and ``.env`` are read.
        stream: Binary stream for ``LogManager``. Defaults to stdout.
        s3: Pre-built boto3 client. Production leaves this unset. The client is still
            constructed here, with this task's child logger.
        install_process_logging: When true, install ``sys.excepthook`` and the
            additive stdlib handler before the context. Does not remove handlers
            already on the root.

    Yields:
        The create-buckets runner, valid until the block ends.
    """
    # Settings are read from the environment. The required fields are not constructor
    # arguments pyright can see.
    task_config = config if config is not None else CreateBucketsTaskConfig()  # pyright: ignore[reportCallIssue]

    def build_state(
        built_config: CreateBucketsTaskConfig,
        log_manager: LogManager,
    ) -> CreateBucketsTaskState:
        """Close over the S3 test double while matching the manager's callback.

        Args:
            built_config: The config the manager was given.
            log_manager: The manager's log manager.

        Returns:
            The create-buckets state, with no connection opened yet.
        """
        return _build_create_buckets_task_state(built_config, log_manager, s3=s3)

    manager = LifecycleManager(
        task_config,
        ProcessIdentity(
            env=task_config.ENV,
            dag_id=GITHUB_ISSUES_DAG_ID,
            airflow_task=CREATE_BUCKETS_AIRFLOW_TASK_ID,
        ),
        stream=stream,
        build_state=build_state,
        init_resources=_init_create_buckets_task_resources,
        teardown_resources=_teardown_create_buckets_task_resources,
        build_runner=_build_create_buckets_task_runner,
    )
    if install_process_logging:
        manager.install_process_logging()
    async with manager.create_task_runner() as task_runner:
        yield task_runner
