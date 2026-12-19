"""Clients, services, and state for the create-buckets task."""

from dataclasses import dataclass

from app.clients import S3Client
from app.logger import LogManager
from app.services import BucketEnsurer


@dataclass(frozen=True, slots=True)
class CreateBucketsTaskClients:
    """Clients the create-buckets task opens.

    Declare fields in topological order: a client must appear after everything it
    depends on, because that same order drives startup, and its reverse drives shutdown.

    Every client's ``stop()`` must be safe to call when ``start()`` never ran or failed
    partway. A failed startup still runs teardown.
    """

    s3: S3Client


@dataclass(frozen=True, slots=True)
class CreateBucketsTaskServices:
    """Services the create-buckets runner is allowed to call.

    A service never reaches for a client. The composition root hands it the ones it
    declared. This is everything the runner receives.
    """

    bucket_ensurer: BucketEnsurer


@dataclass(frozen=True, slots=True)
class CreateBucketsTaskState:
    """Everything the create-buckets task builds once and keeps until teardown.

    The runner is not a field. The composition root yields it separately, with
    ``services`` only.

    Attributes:
        clients: Connections to external resources, in startup order.
        services: Business logic, built on top of ``clients``.
        log_manager: Source of every child logger. A direct field rather than a client,
            because it owns no connection and is needed before any client is built.
    """

    clients: CreateBucketsTaskClients
    services: CreateBucketsTaskServices
    log_manager: LogManager
