"""``create_bucket`` sends the region constraint S3 requires, and treats ownership as success."""

import pytest
from botocore.exceptions import ClientError

from app.clients import S3Client
from app.logger import LogManager
from tests.unit.clients.object_storage.s3_client.helpers import (
    RecordingS3,
    client_error,
    storage_config,
)


def test_us_east_1_omits_the_location_constraint(log_manager: LogManager) -> None:
    """The default region creates a bucket without a location constraint."""
    recording = RecordingS3()
    client = S3Client(storage_config(), log_manager.get_child_logger("S3Client"), s3=recording)
    client.start()
    try:
        client.create_bucket("github-raw")
    finally:
        client.stop()

    assert recording.created == [{"Bucket": "github-raw"}]


def test_another_region_sends_the_location_constraint(log_manager: LogManager) -> None:
    """A non-default region must name itself in the create call."""
    recording = RecordingS3()
    client = S3Client(
        storage_config(REGION="eu-west-1"),
        log_manager.get_child_logger("S3Client"),
        s3=recording,
    )
    client.start()
    try:
        client.create_bucket("github-raw")
    finally:
        client.stop()

    assert recording.created == [
        {
            "Bucket": "github-raw",
            "CreateBucketConfiguration": {"LocationConstraint": "eu-west-1"},
        }
    ]


def test_bucket_already_owned_is_success(log_manager: LogManager) -> None:
    """Owning the bucket already is not a failure."""
    recording = RecordingS3(error=client_error("BucketAlreadyOwnedByYou"))
    client = S3Client(storage_config(), log_manager.get_child_logger("S3Client"), s3=recording)
    client.start()
    try:
        client.create_bucket("github-raw")
    finally:
        client.stop()


def test_bucket_already_exists_raises(log_manager: LogManager) -> None:
    """A name owned by someone else still fails."""
    recording = RecordingS3(error=client_error("BucketAlreadyExists"))
    client = S3Client(storage_config(), log_manager.get_child_logger("S3Client"), s3=recording)
    client.start()
    try:
        with pytest.raises(ClientError):
            client.create_bucket("github-raw")
    finally:
        client.stop()
