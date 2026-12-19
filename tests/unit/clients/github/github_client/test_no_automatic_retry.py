"""The production SDK does not sleep through a GitHub rate-limit reset."""

from app.clients import GithubClient
from app.config import GithubIssuesConfig
from app.logger import LogManager


def test_the_sdk_is_built_without_automatic_retry(log_manager: LogManager) -> None:
    """A rate-limit response fails the task instead of waiting for the reset."""
    client = GithubClient(
        GithubIssuesConfig(),
        log_manager.get_child_logger("GithubClient"),
    )

    # The retry policy is stored on the SDK built for production. There is no public accessor.
    assert client._github.config.auto_retry is None  # pyright: ignore[reportPrivateUsage]
