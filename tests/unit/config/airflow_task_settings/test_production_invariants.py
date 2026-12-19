"""Settings that are individually valid but unsafe in production are rejected."""

from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Environment, LogLevel
from app.config.airflow_task_settings import AirflowTaskSettings
from tests.load_task_config import (
    fetch_settings_env,
    load_aggregate_task_config,
    load_fetch_task_config,
)

_LOADERS: tuple[Callable[[Path], AirflowTaskSettings], ...] = (
    load_fetch_task_config,
    load_aggregate_task_config,
)


@pytest.mark.parametrize("load_config", _LOADERS)
def test_debug_logging_is_rejected_in_prod(
    tmp_path: Path,
    load_config: Callable[[Path], AirflowTaskSettings],
) -> None:
    """``LOGGER__MIN_LOG_LEVEL=debug`` with ``ENV=prod`` fails for every task config."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        fetch_settings_env("ENV=prod", "LOGGER__MIN_LOG_LEVEL=debug"),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError, match="not allowed when ENV=prod"):
        load_config(env_file)


@pytest.mark.parametrize("load_config", _LOADERS)
@pytest.mark.parametrize("env", [Environment.LOCAL, Environment.DEV, Environment.STAGING])
def test_debug_logging_is_allowed_outside_prod(
    tmp_path: Path,
    load_config: Callable[[Path], AirflowTaskSettings],
    env: Environment,
) -> None:
    """Every non-production environment may log at ``debug``."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        fetch_settings_env(f"ENV={env.value}", "LOGGER__MIN_LOG_LEVEL=debug"),
        encoding="utf-8",
    )

    config = load_config(env_file)

    assert config.ENV is env
    assert config.logger.MIN_LOG_LEVEL is LogLevel.DEBUG
