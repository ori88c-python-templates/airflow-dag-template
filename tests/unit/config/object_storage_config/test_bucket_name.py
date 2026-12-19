"""A bucket name must be a lowercase S3 name."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from tests.load_task_config import fetch_settings_env, load_fetch_task_config


def test_a_bucket_name_that_is_not_a_lowercase_s3_name_is_rejected(tmp_path: Path) -> None:
    """An uppercase or otherwise illegal bucket name fails config loading."""
    env_file = tmp_path / "settings.env"
    env_file.write_text(fetch_settings_env("OBJECT_STORAGE__RAW_BUCKET=GitHub"), encoding="utf-8")

    with pytest.raises(ValidationError):
        load_fetch_task_config(env_file)
