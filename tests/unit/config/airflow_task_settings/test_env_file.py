"""Owned env prefixes are validated. Every other prefix is left for another task."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Environment, LogLevel
from tests.load_task_config import (
    fetch_settings_env,
    load_aggregate_task_config,
    load_fetch_task_config,
)


def test_nested_logger_key_reaches_the_fetch_model(tmp_path: Path) -> None:
    """``LOGGER__MIN_LOG_LEVEL`` lands on ``FetchTaskConfig.logger``."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        fetch_settings_env("LOGGER__MIN_LOG_LEVEL=error"),
        encoding="utf-8",
    )

    config = load_fetch_task_config(env_file)

    assert config.logger.MIN_LOG_LEVEL is LogLevel.ERROR


def test_foreign_prefix_is_ignored(tmp_path: Path) -> None:
    """A key owned by no task in this process is dropped, not a startup error."""
    env_file = tmp_path / ".env"
    env_file.write_text(fetch_settings_env("REDIS__HOST=127.0.0.1"), encoding="utf-8")

    config = load_fetch_task_config(env_file)

    assert config.ENV is Environment.DEV


def test_typo_inside_an_owned_prefix_fails(tmp_path: Path) -> None:
    """``LOGGER__NOT_A_FIELD`` is an owned prefix, so the typo is rejected."""
    env_file = tmp_path / ".env"
    env_file.write_text(fetch_settings_env("LOGGER__NOT_A_FIELD=error"), encoding="utf-8")

    with pytest.raises(ValidationError) as exc_info:
        load_fetch_task_config(env_file)

    (error,) = exc_info.value.errors()
    assert error["type"] == "extra_forbidden"


def test_github_settings_reach_the_fetch_config(tmp_path: Path) -> None:
    """``GITHUB_ISSUES__MAX_ISSUES`` lands on the nested GitHub model."""
    env_file = tmp_path / ".env"
    env_file.write_text(fetch_settings_env("GITHUB_ISSUES__MAX_ISSUES=7"), encoding="utf-8")

    config = load_fetch_task_config(env_file)

    assert config.github_issues.MAX_ISSUES == 7


def test_github_settings_reach_the_aggregate_config(tmp_path: Path) -> None:
    """The aggregate task reads ``GITHUB_ISSUES__`` for the shared temp directory."""
    env_file = tmp_path / ".env"
    env_file.write_text(fetch_settings_env("GITHUB_ISSUES__MAX_ISSUES=7"), encoding="utf-8")

    config = load_aggregate_task_config(env_file)

    assert config.github_issues.MAX_ISSUES == 7


def test_github_typo_fails_the_fetch_config(tmp_path: Path) -> None:
    """A typo under ``GITHUB_ISSUES__`` fails the task that owns that prefix."""
    env_file = tmp_path / ".env"
    env_file.write_text(fetch_settings_env("GITHUB_ISSUES__NOT_A_FIELD=1"), encoding="utf-8")

    with pytest.raises(ValidationError) as exc_info:
        load_fetch_task_config(env_file)

    assert exc_info.value.errors()[0]["type"] == "extra_forbidden"


def test_aggregate_logger_key_reaches_its_model(tmp_path: Path) -> None:
    """The aggregate task reads the same logger prefix the fetch task does."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        fetch_settings_env("LOGGER__MIN_LOG_LEVEL=warning"),
        encoding="utf-8",
    )

    config = load_aggregate_task_config(env_file)

    assert config.logger.MIN_LOG_LEVEL is LogLevel.WARNING
