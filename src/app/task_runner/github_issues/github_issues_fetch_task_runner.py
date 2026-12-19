"""Orchestrator for the GitHub-issues fetch task."""

from pathlib import Path
from typing import Final

from structlog.typing import FilteringBoundLogger

from app.models import GithubIssueInfo, StoredObject
from app.state.github_issues import FetchTaskServices


class FetchTaskRunner:
    """Decides what the fetch task runs, and in which order.

    Keep this class thin. The work of each step lives in a service, so every step is
    unit-tested on its own and this class is tested with ``AsyncMock`` services. Data
    transformation, retries, loops over records, or any I/O here means a service is
    missing.

    It receives this task's services only, never its clients and never another task's
    services. Reaching a client from here would put business logic in the orchestrator.
    """

    def __init__(self, services: FetchTaskServices, logger: FilteringBoundLogger) -> None:
        """Store the started services and the injected logger.

        Args:
            services: Built and started by the composition root before this runner exists.
            logger: Child logger named after this class.
        """
        self._services: Final = services
        self._logger: Final = logger

    async def run(self) -> StoredObject:
        """Clear leftovers, fetch issues, write the CSV, and upload it.

        Returns:
            The bucket and key of the uploaded CSV.
        """
        self._services.issue_csv_writer.clear()
        issues: list[GithubIssueInfo] = await self._services.github_adapter.get_issues()
        path: Path = self._services.issue_csv_writer.write(issues)
        return self._services.raw_object_uploader.upload(path)
