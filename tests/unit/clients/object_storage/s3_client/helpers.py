"""Shared types for the :class:`app.clients.S3Client` tests.

Kept separate from ``conftest.py`` because fixtures are discovered by pytest while these are
imported by name, and importing from a conftest module is discouraged.
"""

from pathlib import Path
from typing import NamedTuple

from botocore.exceptions import ClientError
from pydantic import SecretStr

from app.config import ObjectStorageConfig


class Download(NamedTuple):
    """One recorded download.

    The three strings mean different things, so the record names each position.

    Attributes:
        bucket: Source bucket.
        key: Object key.
        filename: Local path the client was asked to write.
    """

    bucket: str
    key: str
    filename: str


class RecordingS3:
    """Boto3 double that records create and download calls."""

    def __init__(self, error: ClientError | None = None) -> None:
        """Start with no calls.

        Args:
            error: When set, ``create_bucket`` raises it.
        """
        self.error = error
        self.created: list[dict[str, object]] = []
        self.downloads: list[Download] = []
        self.closed = False

    def head_bucket(self, **_kwargs: object) -> None:
        """Accept a head. This double does not record it.

        Args:
            **_kwargs: Boto3 arguments. Ignored.
        """

    def create_bucket(self, **kwargs: object) -> None:
        """Record the create call, then maybe fail.

        Args:
            **kwargs: The boto3 keyword arguments.
        """
        self.created.append(kwargs)
        if self.error is not None:
            raise self.error

    def upload_file(self, filename: str, bucket: str, key: str) -> None:
        """Accept an upload. This double does not record it.

        Args:
            filename: Local path. Ignored.
            bucket: Destination bucket. Ignored.
            key: Object key. Ignored.
        """
        del filename, bucket, key

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        """Record the download and write a marker byte.

        Args:
            bucket: Source bucket.
            key: Object key.
            filename: Local path.
        """
        self.downloads.append(Download(bucket, key, filename))
        Path(filename).write_bytes(b"csv")

    def close(self) -> None:
        """Record that shutdown closed this object."""
        self.closed = True


def storage_config(**overrides: object) -> ObjectStorageConfig:
    """Build a storage config with the required keys.

    Args:
        **overrides: Fields that replace the defaults.

    Returns:
        A valid config unless an override makes it invalid.
    """
    values: dict[str, object] = {
        "ACCESS_KEY_ID": SecretStr("key"),
        "SECRET_ACCESS_KEY": SecretStr("secret"),
    }
    values.update(overrides)
    return ObjectStorageConfig.model_validate(values)


def client_error(code: str) -> ClientError:
    """Build a ``ClientError`` with ``code``.

    Args:
        code: The S3 error code.

    Returns:
        An error the client can inspect.
    """
    return ClientError(
        {
            "Error": {"Code": code, "Message": code},
            "ResponseMetadata": {
                "RequestId": "req",
                "HostId": "host",
                "HTTPStatusCode": 409,
                "HTTPHeaders": {},
                "RetryAttempts": 0,
            },
        },
        "CreateBucket",
    )
