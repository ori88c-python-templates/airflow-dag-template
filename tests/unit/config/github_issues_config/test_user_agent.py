"""The GitHub user agent defaults to the package name and can be overridden."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import PACKAGE_NAME
from app.config.github_issues_config import GithubIssuesConfig
from tests.load_task_config import fetch_settings_env, load_fetch_task_config


def test_user_agent_defaults_to_the_package_name() -> None:
    """A deployment that sets nothing still sends a stable agent."""
    assert GithubIssuesConfig().USER_AGENT == PACKAGE_NAME


def test_blank_user_agent_is_rejected() -> None:
    """An empty agent is not a usable HTTP identity."""
    with pytest.raises(ValidationError):
        GithubIssuesConfig(USER_AGENT="")


def test_env_overrides_the_user_agent(tmp_path: Path) -> None:
    """``GITHUB_ISSUES__USER_AGENT`` replaces the package-name default."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        fetch_settings_env("GITHUB_ISSUES__USER_AGENT=custom-agent"),
        encoding="utf-8",
    )

    config = load_fetch_task_config(env_file)

    assert config.github_issues.USER_AGENT == "custom-agent"
