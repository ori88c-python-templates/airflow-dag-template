"""Shared GitHub Search API doubles for unit tests.

The JSON is a real two-item search payload, trimmed of optional fields the SDK
does not require. ``mock_github`` serves it over ``httpx2.MockTransport`` so no
test binds a socket or spends a search-rate-limit slot. ``build_client_factory``
wraps that SDK in a real ``GithubClient``.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import httpx2
from githubkit import GitHub
from githubkit.auth import TokenAuthStrategy, UnauthAuthStrategy

from app.clients import GithubClient
from app.config import GithubIssuesConfig
from app.logger import LogManager

_FAKE_PATH: Final = Path(__file__).with_name("fake_github_search.json")

FAKE_GITHUB_SEARCH: Final[dict[str, Any]] = json.loads(_FAKE_PATH.read_text(encoding="utf-8"))

FAKE_RATE_LIMIT: Final[dict[str, Any]] = {
    "resources": {
        "core": {"limit": 60, "remaining": 59, "reset": 1700000000, "used": 1},
        "search": {"limit": 10, "remaining": 9, "reset": 1700000000, "used": 1},
    }
}

_RATE_LIMIT_PATH: Final = "/rate_limit"
_SEARCH_PATH: Final = "/search/repositories"
_ISSUES_SUFFIX: Final = "/issues"


@dataclass
class MockGithub:
    """A githubkit client on ``MockTransport``, plus the requests it received.

    Attributes:
        github: Pass this to ``GithubClient(..., github=...)``.
        requests: Every HTTP request the transport handled, in order.
    """

    github: GitHub[Any]
    requests: list[httpx2.Request] = field(default_factory=lambda: [])


def github_issue(  # noqa: PLR0913
    *,
    number: int,
    state: str = "open",
    comments: int = 0,
    created_at: str = "2026-12-03T10:00:00Z",
    labels: list[str] | None = None,
    pull_request: bool = False,
) -> dict[str, Any]:
    """Build one issue-listing payload the SDK can parse.

    Args:
        number: Issue number.
        state: ``open`` or ``closed``.
        comments: Comment count.
        created_at: ISO-8601 creation time.
        labels: Label names.
        pull_request: When true, the entry is a pull request and the adapter skips it.

    Returns:
        A JSON object for ``GET /repos/{owner}/{repo}/issues``.
    """
    user = {
        "login": "octocat",
        "id": 1,
        "node_id": "MDQ6VXNlcjE=",
        "avatar_url": "https://github.com/images/error/octocat.gif",
        "gravatar_id": "",
        "url": "https://api.github.com/users/octocat",
        "html_url": "https://github.com/octocat",
        "followers_url": "https://api.github.com/users/octocat/followers",
        "following_url": "https://api.github.com/users/octocat/following{/other_user}",
        "gists_url": "https://api.github.com/users/octocat/gists{/gist_id}",
        "starred_url": "https://api.github.com/users/octocat/starred{/owner}{/repo}",
        "subscriptions_url": "https://api.github.com/users/octocat/subscriptions",
        "organizations_url": "https://api.github.com/users/octocat/orgs",
        "repos_url": "https://api.github.com/users/octocat/repos",
        "events_url": "https://api.github.com/users/octocat/events{/privacy}",
        "received_events_url": "https://api.github.com/users/octocat/received_events",
        "type": "User",
        "site_admin": False,
    }
    body: dict[str, Any] = {
        "id": number,
        "node_id": f"I_{number}",
        "url": f"https://api.github.com/repos/apache/airflow/issues/{number}",
        "repository_url": "https://api.github.com/repos/apache/airflow",
        "labels_url": "https://api.github.com/repos/apache/airflow/issues/1/labels{/name}",
        "comments_url": f"https://api.github.com/repos/apache/airflow/issues/{number}/comments",
        "events_url": f"https://api.github.com/repos/apache/airflow/issues/{number}/events",
        "html_url": f"https://github.com/apache/airflow/issues/{number}",
        "number": number,
        "state": state,
        "title": f"Issue {number}",
        "user": user,
        "labels": [
            {
                "id": index,
                "node_id": f"L_{index}",
                "url": "https://api.github.com/repos/apache/airflow/labels/bug",
                "name": name,
                "color": "ffffff",
                "default": False,
            }
            for index, name in enumerate(labels or [], start=1)
        ],
        "milestone": None,
        "locked": False,
        "comments": comments,
        "closed_at": None,
        "created_at": created_at,
        "updated_at": created_at,
    }
    if pull_request:
        body["pull_request"] = {
            "url": f"https://api.github.com/repos/apache/airflow/pulls/{number}",
            "html_url": f"https://github.com/apache/airflow/pull/{number}",
            "diff_url": f"https://github.com/apache/airflow/pull/{number}.diff",
            "patch_url": f"https://github.com/apache/airflow/pull/{number}.patch",
        }
    return body


def mock_github(  # noqa: PLR0913
    *,
    token: str | None = None,
    search_status: int = 200,
    search_body: dict[str, Any] | None = None,
    incomplete_results: bool | None = None,
    issues: list[dict[str, Any]] | None = None,
    issues_have_next_page: bool = False,
) -> MockGithub:
    """Build an SDK instance that answers ``/rate_limit`` and ``/search/repositories``.

    Retries are off: a 503 in a unit test should surface as ``RequestFailed``, not
    wait through githubkit's default three-attempt backoff.

    Args:
        token: When set, the client sends ``Authorization: token ...``. When omitted,
            the request is unauthenticated, matching production without a token.
        search_status: HTTP status for the search endpoint. ``/rate_limit`` is
            always 200.
        search_body: JSON body for the search endpoint. Defaults to
            ``FAKE_GITHUB_SEARCH``.
        incomplete_results: Override the ``incomplete_results`` flag on the default
            body. Ignored when ``search_body`` is supplied.
        issues: JSON list for the issues endpoint. Defaults to an empty page.
        issues_have_next_page: When true, the issues response advertises a second page.
            Requesting that page returns 500 so a test can see that pagination continued.

    Returns:
        The SDK instance and the list that will collect every request it makes.
    """
    body = search_body if search_body is not None else dict(FAKE_GITHUB_SEARCH)
    if search_body is None and incomplete_results is not None:
        body["incomplete_results"] = incomplete_results
    issues_payload = [] if issues is None else issues

    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        """Route the two endpoints the client uses and record the request.

        Args:
            request: The outgoing call githubkit built.

        Returns:
            A canned response, or 404 for any other path.
        """
        requests.append(request)
        path = request.url.path
        if path.endswith(_RATE_LIMIT_PATH):
            return httpx2.Response(200, json=FAKE_RATE_LIMIT)
        if path.endswith(_SEARCH_PATH):
            return httpx2.Response(search_status, json=body)
        if path.rstrip("/").endswith(_ISSUES_SUFFIX):
            if request.url.params.get("page") == "2":
                return httpx2.Response(500, json={"message": "page 2 was requested"})
            headers: dict[str, str] = {}
            if issues_have_next_page:
                headers["Link"] = (
                    '<https://api.github.com/repos/apache/airflow/issues?page=2>; rel="next"'
                )
            return httpx2.Response(200, json=issues_payload, headers=headers)
        return httpx2.Response(404, json={"message": "Not Found"})

    auth = TokenAuthStrategy(token) if token is not None else UnauthAuthStrategy()
    github = GitHub(
        auth,
        async_transport=httpx2.MockTransport(handler),
        http_cache=False,
        auto_retry=False,
    )
    return MockGithub(github=github, requests=requests)


MakeClient = Callable[..., tuple[GithubClient, MockGithub]]


def build_client_factory(log_manager: LogManager) -> MakeClient:
    """Return a factory that wraps ``mock_github`` in a real ``GithubClient``.

    Args:
        log_manager: Shared test manager; the client's records land on ``sink``.

    Returns:
        A callable of the same keyword arguments as ``mock_github``, plus an
        optional ``config``, that returns the client and the mock it talks to.
    """

    def factory(
        config: GithubIssuesConfig | None = None,
        **mock_kwargs: Any,
    ) -> tuple[GithubClient, MockGithub]:
        """Construct the client around a fresh mock transport.

        Args:
            config: Token and timeout. Defaults to the demo values.
            **mock_kwargs: Forwarded to ``mock_github``.

        Returns:
            The client under test and the mock that recorded its requests.
        """
        mocked = mock_github(**mock_kwargs)
        client = GithubClient(
            config if config is not None else GithubIssuesConfig(),
            log_manager.get_child_logger("GithubClient"),
            github=mocked.github,
        )
        return client, mocked

    return factory
