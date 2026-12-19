"""Pull requests are skipped, and fetching stops at the configured issue count."""

from datetime import UTC, datetime

from app.config import GithubIssuesConfig
from app.logger import LogManager
from app.models import GithubIssueInfo
from app.services import GithubAdapter
from tests.fake_github_search import build_client_factory, github_issue


async def test_pull_requests_do_not_count_and_fetching_stops_at_max_issues(
    log_manager: LogManager,
) -> None:
    """One real issue is kept when the limit is one, and page two is not requested."""
    client, mocked = build_client_factory(log_manager)(
        issues=[
            github_issue(number=1, pull_request=True),
            github_issue(number=2, state="open", comments=4, labels=["bug", "api"]),
            github_issue(number=3, state="closed"),
        ],
        issues_have_next_page=True,
    )
    adapter = GithubAdapter(
        client,
        GithubIssuesConfig(MAX_ISSUES=1),
        log_manager.get_child_logger("GithubAdapter"),
    )
    await client.start()
    try:
        issues = await adapter.get_issues()
    finally:
        await client.stop()

    assert issues == [
        GithubIssueInfo(
            issue_number=2,
            created_at=datetime(2026, 12, 3, 10, 0, tzinfo=UTC),
            state="open",
            comments=4,
            labels=("bug", "api"),
        ),
    ]
    issue_requests = [
        request for request in mocked.requests if request.url.path.rstrip("/").endswith("/issues")
    ]
    assert len(issue_requests) == 1
    assert issue_requests[0].url.params.get("page") != "2"


async def test_the_page_limit_returns_the_issues_found_without_another_page(
    log_manager: LogManager,
) -> None:
    """One page is enough to stop, even when more issues than that page remain."""
    client, mocked = build_client_factory(log_manager)(
        issues=[github_issue(number=2, state="open", comments=4)],
        issues_have_next_page=True,
    )
    adapter = GithubAdapter(
        client,
        GithubIssuesConfig(MAX_ISSUES=180, MAX_PAGES=1),
        log_manager.get_child_logger("GithubAdapter"),
    )
    await client.start()
    try:
        issues = await adapter.get_issues()
    finally:
        await client.stop()

    assert [issue.issue_number for issue in issues] == [2]
    issue_requests = [
        request for request in mocked.requests if request.url.path.rstrip("/").endswith("/issues")
    ]
    assert len(issue_requests) == 1
    assert issue_requests[0].url.params.get("page") != "2"
