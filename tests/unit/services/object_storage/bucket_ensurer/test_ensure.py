"""A missing bucket is created. A forbidden head is not treated as missing."""

from typing import NamedTuple
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError

from app.clients import S3Client
from app.logger import LogManager
from app.services import BucketEnsurer


class _Built(NamedTuple):
    """An ensurer and the client double it calls.

    The two objects have different jobs, so the record names which is which.

    Attributes:
        ensurer: The service under test.
        client: The injected S3 double. Its calls are this service's only output.
    """

    ensurer: BucketEnsurer
    client: Mock


def _error(code: str, status: int) -> ClientError:
    """Build a head-bucket error.

    Args:
        code: S3 error code.
        status: HTTP status.

    Returns:
        The error ``head_bucket`` raises.
    """
    return ClientError(
        {
            "Error": {"Code": code, "Message": code},
            "ResponseMetadata": {
                "RequestId": "req",
                "HostId": "host",
                "HTTPStatusCode": status,
                "HTTPHeaders": {},
                "RetryAttempts": 0,
            },
        },
        "HeadBucket",
    )


def _ensurer(log_manager: LogManager, head_error: ClientError | None) -> _Built:
    """Build an ensurer whose client fails ``head_bucket`` when asked.

    Args:
        log_manager: Source of the child logger.
        head_error: When set, ``head_bucket`` raises it.

    Returns:
        The ensurer and the client double.
    """
    client = Mock(spec=S3Client)
    if head_error is not None:
        client.head_bucket.side_effect = head_error
    ensurer = BucketEnsurer(
        client,
        "github-raw",
        "github-processed",
        log_manager.get_child_logger("BucketEnsurer"),
    )
    return _Built(ensurer, client)


def test_a_missing_bucket_is_created(log_manager: LogManager) -> None:
    """HTTP 404 from the head is followed by one create."""
    ensurer, client = _ensurer(log_manager, _error("404", 404))

    ensurer.ensure_raw_bucket()

    client.create_bucket.assert_called_once_with("github-raw")


def test_an_existing_bucket_is_not_created(log_manager: LogManager) -> None:
    """A successful head leaves the bucket alone."""
    ensurer, client = _ensurer(log_manager, None)

    ensurer.ensure_processed_bucket()

    client.create_bucket.assert_not_called()


def test_a_forbidden_head_propagates(log_manager: LogManager) -> None:
    """HTTP 403 is not treated as a missing bucket."""
    ensurer, client = _ensurer(log_manager, _error("403", 403))

    with pytest.raises(ClientError):
        ensurer.ensure_raw_bucket()

    client.create_bucket.assert_not_called()
