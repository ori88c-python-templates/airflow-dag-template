"""Translate a GitHub issue listing into the raw report's records."""

from datetime import UTC, datetime
from typing import Final

from githubkit.utils import Unset
from structlog.typing import FilteringBoundLogger

from app.clients import GithubClient
from app.config import GithubIssuesConfig
from app.models import GithubIssueInfo


class GithubAdapter:
    """Fetch the newest issues of the configured repository.

    Knows the GitHub-specific shape (pull requests mixed into the issue listing, label
    objects, creation timestamps) so the task runner and the writer never have to.
    """

    def __init__(
        self,
        github_client: GithubClient,
        config: GithubIssuesConfig,
        logger: FilteringBoundLogger,
    ) -> None:
        """Store the client, the repository limit, and the injected logger.

        Args:
            github_client: Already-started client that talks to GitHub.
            config: Which repository and how many issues to keep. Read here rather
                than passed per call because a run reports on one repository.
            logger: Child logger named after this class.
        """
        self._github_client: Final = github_client
        self._config: Final = config
        self._logger: Final = logger

    async def get_issues(self) -> list[GithubIssueInfo]:
        """Return up to ``MAX_ISSUES`` issues, newest creation time first.

        Pull requests are skipped and do not count toward the limit. Pagination stops
        once that many issues have been kept, or once ``MAX_PAGES`` pages have been
        read. A short listing is returned as it is.

        Returns:
            One record per kept issue, newest first. Empty when the listing ends
            before ``MAX_ISSUES`` issues remain after pull requests are skipped.

        Raises:
            githubkit.exception.RequestFailed: If GitHub rejects a page.
        """
        owner = self._config.OWNER
        repo = self._config.REPO
        issues: list[GithubIssueInfo] = []
        async for item in self._github_client.iter_issues(
            owner,
            repo,
            max_pages=self._config.MAX_PAGES,
        ):
            if _is_pull_request(item.pull_request):
                continue
            issues.append(
                GithubIssueInfo(
                    issue_number=item.number,
                    created_at=_as_utc(item.created_at),
                    state=item.state,
                    comments=item.comments,
                    labels=tuple(_label_name(label) for label in item.labels),
                )
            )
            if len(issues) >= self._config.MAX_ISSUES:
                break

        self._logger.info(
            "github_adapter.issues.fetched",
            owner=owner,
            repo=repo,
            count=len(issues),
        )
        return issues


def _is_pull_request(pull_request: object) -> bool:
    """Return whether an issue-listing entry is a pull request.

    Args:
        pull_request: The SDK's ``pull_request`` field. Absent entries are ``Unset``
            or ``None``. A pull request carries an object.

    Returns:
        True when the entry should be skipped.
    """
    return pull_request is not None and not isinstance(pull_request, Unset)


def _as_utc(created_at: datetime) -> datetime:
    """Return ``created_at`` as an aware UTC timestamp.

    Args:
        created_at: The timestamp GitHub returned. Naive values are treated as UTC.

    Returns:
        The same moment with ``tzinfo`` set to UTC.
    """
    if created_at.tzinfo is None:
        return created_at.replace(tzinfo=UTC)
    return created_at.astimezone(UTC)


def _label_name(label: object) -> str:
    """Return the display name of one label.

    Args:
        label: A label name, or an SDK label object with a ``name`` attribute.

    Returns:
        The label name.
    """
    if isinstance(label, str):
        return label
    name = getattr(label, "name", None)
    if isinstance(name, str):
        return name
    return str(label)
