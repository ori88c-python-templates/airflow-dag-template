"""A repository URL must name exactly one GitHub repository."""

import pytest
from pydantic import ValidationError

from app.config import GithubIssuesConfig


def test_default_repository_is_pallets_flask() -> None:
    """The demo repository is pallets/flask when nothing is set."""
    config = GithubIssuesConfig()

    assert config.OWNER == "pallets"
    assert config.REPO == "flask"


def test_trailing_slash_still_names_the_repository() -> None:
    """A copied URL with a trailing slash is the same repository."""
    config = GithubIssuesConfig.model_validate(
        {"REPO_URL": "https://github.com/apache/airflow/"},
    )

    assert config.OWNER == "apache"
    assert config.REPO == "airflow"


@pytest.mark.parametrize(
    "url",
    [
        "https://gitlab.com/apache/airflow",
        "https://github.com/apache",
        "https://github.com/apache/airflow/issues",
    ],
)
def test_a_url_that_is_not_one_github_repository_is_rejected(url: str) -> None:
    """The host must be github.com and the path must be owner/name."""
    with pytest.raises(ValidationError):
        GithubIssuesConfig.model_validate({"REPO_URL": url})
