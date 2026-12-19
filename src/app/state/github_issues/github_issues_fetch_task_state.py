"""Clients, services, and state for the GitHub-issues fetch task."""

from dataclasses import dataclass

from app.clients import GithubClient, S3Client
from app.logger import LogManager
from app.services import GithubAdapter, IssueCsvWriter, RawObjectUploader


@dataclass(frozen=True, slots=True)
class FetchTaskClients:
    """Clients the fetch task opens.

    Declare fields in topological order: a client must appear after everything it
    depends on, because that same order drives startup, and its reverse drives shutdown.
    The object store starts before GitHub and stops after it.

    Every client's ``stop()`` must be safe to call when ``start()`` never ran or failed
    partway. A failed startup still runs teardown.
    """

    s3: S3Client
    github: GithubClient


@dataclass(frozen=True, slots=True)
class FetchTaskServices:
    """Services the fetch task runner is allowed to call.

    A service never reaches for a client. The composition root hands it the ones it
    declared. This is everything the fetch task runner receives.
    """

    github_adapter: GithubAdapter
    issue_csv_writer: IssueCsvWriter
    raw_object_uploader: RawObjectUploader


@dataclass(frozen=True, slots=True)
class FetchTaskState:
    """Everything the fetch task builds once and keeps until teardown.

    The runner is not a field. The composition root yields it separately, with
    ``services`` only, so this object never leaves the lifecycle package.

    Attributes:
        clients: Connections to external resources, in startup order.
        services: Business logic, built on top of ``clients``.
        log_manager: Source of every child logger. A direct field rather than a client,
            because it owns no connection and is needed before any client is built.
    """

    clients: FetchTaskClients
    services: FetchTaskServices
    log_manager: LogManager
