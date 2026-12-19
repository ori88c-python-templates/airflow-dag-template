"""The fetch keeps at most 180 issues and requests at most 10 pages."""

import pytest
from pydantic import ValidationError

from app.config import GithubIssuesConfig


def test_the_default_keeps_180_issues_across_at_most_10_pages() -> None:
    """Nothing set uses the production limits."""
    config = GithubIssuesConfig()

    assert config.MAX_ISSUES == 180
    assert config.MAX_PAGES == 10


def test_an_eleventh_page_is_rejected() -> None:
    """The page cap cannot be raised past 10."""
    with pytest.raises(ValidationError):
        GithubIssuesConfig(MAX_PAGES=11)
