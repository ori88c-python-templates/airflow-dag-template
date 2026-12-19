"""Issue listing asks for every state, newest created first."""

from tests.fake_github_search import MakeClient, github_issue


async def test_iter_issues_requests_all_states_created_descending_and_yields_the_page(
    make_client: MakeClient,
) -> None:
    """The page is returned, and the query does not ask for a second page."""
    client, mocked = make_client(issues=[github_issue(number=7, state="closed", comments=3)])
    await client.start()
    try:
        issues = [issue async for issue in client.iter_issues("apache", "airflow", max_pages=10)]
    finally:
        await client.stop()

    assert [issue.number for issue in issues] == [7]
    issue_requests = [
        request for request in mocked.requests if request.url.path.rstrip("/").endswith("/issues")
    ]
    assert len(issue_requests) == 1
    params = issue_requests[0].url.params
    assert params["state"] == "all"
    assert params["sort"] == "created"
    assert params["direction"] == "desc"
    assert params["per_page"] == "100"
