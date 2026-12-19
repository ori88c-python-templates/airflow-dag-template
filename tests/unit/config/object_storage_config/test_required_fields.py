"""Object-storage credentials are required."""

import pytest
from pydantic import SecretStr, ValidationError

from app.config import ObjectStorageConfig


def test_both_keys_are_required() -> None:
    """A model with no credentials does not construct."""
    with pytest.raises(ValidationError):
        ObjectStorageConfig()  # pyright: ignore[reportCallIssue]


def test_default_bucket_names_are_accepted() -> None:
    """The demo bucket names are valid when the keys are present."""
    config = ObjectStorageConfig(
        ACCESS_KEY_ID=SecretStr("key"),
        SECRET_ACCESS_KEY=SecretStr("secret"),
    )

    assert config.RAW_BUCKET == "github-raw"
    assert config.PROCESSED_BUCKET == "github-processed"
    assert "secret" not in repr(config)
