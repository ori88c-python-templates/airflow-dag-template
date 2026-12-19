"""Orchestrator for the create-buckets task."""

from typing import Final

from structlog.typing import FilteringBoundLogger

from app.state.github_issues import CreateBucketsTaskServices


class CreateBucketsTaskRunner:
    """Decides what the create-buckets task runs, and in which order.

    Keep this class thin. It receives this task's services only, never its clients.
    """

    def __init__(
        self,
        services: CreateBucketsTaskServices,
        logger: FilteringBoundLogger,
    ) -> None:
        """Store the started services and the injected logger.

        Args:
            services: Built and started by the composition root before this runner exists.
            logger: Child logger named after this class.
        """
        self._services: Final = services
        self._logger: Final = logger

    async def run(self) -> None:
        """Create the raw bucket, then the processed bucket, when either is missing."""
        self._services.bucket_ensurer.ensure_raw_bucket()
        self._services.bucket_ensurer.ensure_processed_bucket()
