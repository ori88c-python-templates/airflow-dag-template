"""Orchestrator for the GitHub-issues aggregate task."""

from pathlib import Path
from typing import Final

from structlog.typing import FilteringBoundLogger

from app.models import StoredObject
from app.state.github_issues import AggregateTaskServices


class AggregateTaskRunner:
    """Decides what the aggregate task runs, and in which order.

    Keep this class thin. It receives this task's services only, never its clients and
    never another task's services.
    """

    def __init__(self, services: AggregateTaskServices, logger: FilteringBoundLogger) -> None:
        """Store the started services and the injected logger.

        Args:
            services: Built and started by the composition root before this runner exists.
            logger: Child logger named after this class.
        """
        self._services: Final = services
        self._logger: Final = logger

    async def run(self, raw_object: StoredObject) -> StoredObject:
        """Download the raw CSV, aggregate it, and upload the daily statistics.

        Args:
            raw_object: Bucket and key of the raw issues CSV.

        Returns:
            Bucket and key of the processed CSV.
        """
        self._services.issue_workspace.clear()
        source: Path = self._services.raw_csv_downloader.download(raw_object)
        output: Path = self._services.issue_daily_stats.aggregate(source)
        return self._services.processed_object_uploader.upload(output, raw_object)
