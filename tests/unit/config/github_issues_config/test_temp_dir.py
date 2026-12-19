"""The temp directory is absolute and chosen at config construction."""

import tempfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import GithubIssuesConfig
from tests.load_task_config import fetch_settings_env, load_fetch_task_config


def test_default_temp_dir_is_under_the_process_temp_directory() -> None:
    """An unset value uses the process temp directory plus ``github-issues``."""
    config = GithubIssuesConfig()

    assert Path(tempfile.gettempdir()).resolve() / "github-issues" == config.TEMP_PATH
    assert config.TEMP_PATH.is_absolute()


def test_relative_temp_dir_is_resolved_when_the_config_is_built(tmp_path: Path) -> None:
    """A relative env value becomes absolute against the working directory."""
    env_file = tmp_path / "settings.env"
    env_file.write_text(
        fetch_settings_env("GITHUB_ISSUES__TEMP_DIR=scratch/github"), encoding="utf-8"
    )

    config = load_fetch_task_config(env_file)

    assert (Path.cwd() / "scratch" / "github").resolve() == config.github_issues.TEMP_PATH
    assert config.github_issues.TEMP_PATH.is_absolute()


@pytest.mark.parametrize("value", ["", "   ", "foo/../secret", "foo/./github", "foo//github"])
def test_blank_or_dot_segments_are_rejected(value: str) -> None:
    """The directory cannot be blank or walk out of itself."""
    with pytest.raises(ValidationError):
        GithubIssuesConfig(TEMP_DIR=value)
