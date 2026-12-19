"""Wrapper around the githubkit SDK with explicit lifecycle hooks."""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack
from typing import Any, Final

from githubkit import GitHub
from githubkit.auth import BaseAuthStrategy, TokenAuthStrategy, UnauthAuthStrategy
from githubkit_schemas.latest.models import Issue  # pyright: ignore[reportMissingTypeStubs]
from structlog.typing import FilteringBoundLogger

from app.config import GithubIssuesConfig

_PAGE_SIZE: Final = 100
_OPEN_AND_CLOSED: Final = "all"
_SORT_BY_CREATED: Final = "created"
_NEWEST_FIRST: Final = "desc"


class GithubClient:
    """Owns one GitHub SDK instance and its HTTP connection for the run.

    Construction does not talk to the network: ``GitHub`` is lazy. ``start`` opens the
    connection and proves it works, which is why it runs in the composition root's
    topological init rather than in ``__init__``.
    """

    def __init__(
        self,
        config: GithubIssuesConfig,
        logger: FilteringBoundLogger,
        *,
        github: GitHub[Any] | None = None,
    ) -> None:
        """Build the SDK instance. Does not connect.

        Args:
            config: Token and timeout. The token is consumed here and never logged.
            logger: Child logger named after this class.
            github: Pre-built SDK instance. Production leaves this unset; tests pass one
                on an ``httpx2.MockTransport`` so nothing binds a real socket.
        """
        self._logger: Final = logger
        self._exit_stack: Final = AsyncExitStack()
        # githubkit's GitHub is invariant in its auth strategy, so Token | Unauth
        # cannot be typed as GitHub[BaseAuthStrategy]. Any is the seam tests use too.
        self._github: Final[GitHub[Any]] = (
            github if github is not None else self._build_github(config)
        )

    async def start(self) -> None:
        """Open the connection and confirm GitHub answers.

        ``GitHub`` is an async context manager (``async with GitHub()``). That block
        would close the connection when ``start`` returns, so the exit is held on an
        ``AsyncExitStack`` until ``stop``.

        The probe is ``GET /rate_limit``, which does not count against any quota. A
        missing network or a rejected token therefore fails the run at startup, not at
        the first real request.

        Raises:
            githubkit.exception.GitHubException: If GitHub cannot be reached or rejects
                the credentials. The composition root treats this as a failed startup.
        """
        self._logger.info("github.starting")
        await self._exit_stack.enter_async_context(self._github)
        response = await self._github.rest.rate_limit.async_get()
        resources = response.parsed_data.resources
        self._logger.info(
            "github.started",
            search_remaining=resources.search.remaining,
            core_remaining=resources.core.remaining,
        )

    async def stop(self) -> None:
        """Close the connection.

        Safe to call if ``start`` never ran or failed: an empty exit stack closes
        nothing.
        """
        self._logger.info("github.stopping")
        await self._exit_stack.aclose()
        self._logger.info("github.stopped")

    async def iter_issues(
        self,
        owner: str,
        repo: str,
        *,
        max_pages: int,
    ) -> AsyncIterator[Issue]:
        """Yield issues of ``owner/repo``, newest creation time first.

        One page is fetched at a time, and at most ``max_pages`` pages are requested.
        A page is one response of up to 100 mixed issues and pull requests. The
        listing includes pull requests; this method does not filter them. The caller
        decides when to stop inside a page, including after it has skipped pull
        requests.

        Args:
            owner: Repository owner login, e.g. ``apache``.
            repo: Repository name, e.g. ``airflow``.
            max_pages: How many pages to request. A missing next link stops earlier.

        Yields:
            Issue models in descending creation order, open and closed together.

        Raises:
            githubkit.exception.RequestFailed: If GitHub rejects a page.
        """
        for page in range(1, max_pages + 1):
            response = await self._github.rest.issues.async_list_for_repo(
                owner=owner,
                repo=repo,
                state=_OPEN_AND_CLOSED,
                sort=_SORT_BY_CREATED,
                direction=_NEWEST_FIRST,
                per_page=_PAGE_SIZE,
                page=page,
            )
            for issue in response.parsed_data:
                yield issue
            if not _has_next_page(response.headers.get("link")):
                return

    @staticmethod
    def _build_github(config: GithubIssuesConfig) -> GitHub[Any]:
        """Build the production SDK instance from configuration.

        The HTTP cache is off: a task run is short, so there is nothing for a cache
        to serve on a later request. Automatic retry is off too. A primary rate
        limit must fail the task instead of sleeping until GitHub's reset time.
        The user agent comes from ``USER_AGENT``.

        Args:
            config: Token, timeout, and user agent.

        Returns:
            An SDK instance that has not opened a connection yet.
        """
        auth: BaseAuthStrategy = (
            TokenAuthStrategy(config.TOKEN.get_secret_value())
            if config.TOKEN is not None
            else UnauthAuthStrategy()
        )
        return GitHub(
            auth,
            timeout=config.REQUEST_TIMEOUT_SECONDS,
            http_cache=False,
            auto_retry=False,
            user_agent=config.USER_AGENT,
        )


def _has_next_page(link: str | None) -> bool:
    """Return whether a GitHub ``Link`` header offers another page.

    Args:
        link: The response ``Link`` header, or ``None`` when the page is the last.

    Returns:
        True when the header contains ``rel="next"``.
    """
    return link is not None and 'rel="next"' in link
