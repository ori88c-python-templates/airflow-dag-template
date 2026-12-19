"""Clients, services, and state for the GitHub-issues aggregate task."""

from dataclasses import dataclass

from app.clients import DuckDbClient, S3Client
from app.logger import LogManager
from app.services import (
    IssueDailyStats,
    IssueWorkspace,
    ProcessedObjectUploader,
    RawCsvDownloader,
)


@dataclass(frozen=True, slots=True)
class AggregateTaskClients:
    """Clients the aggregate task opens.

    Declare fields in startup order. Shutdown is the reverse. ``stop`` must be safe
    when ``start`` never ran or failed partway.
    """

    s3: S3Client
    duckdb: DuckDbClient


@dataclass(frozen=True, slots=True)
class AggregateTaskServices:
    """Services the aggregate task runner is allowed to call.

    The runner receives this object and no clients.
    """

    issue_workspace: IssueWorkspace
    raw_csv_downloader: RawCsvDownloader
    issue_daily_stats: IssueDailyStats
    processed_object_uploader: ProcessedObjectUploader


@dataclass(frozen=True, slots=True)
class AggregateTaskState:
    """Everything the aggregate task builds once and keeps until teardown.

    The runner is not a field. The composition root yields it separately, with
    ``services`` only.

    Attributes:
        clients: Connections, in startup order.
        services: Business logic the runner may call.
        log_manager: Source of every child logger. Built before any client.
    """

    clients: AggregateTaskClients
    services: AggregateTaskServices
    log_manager: LogManager
