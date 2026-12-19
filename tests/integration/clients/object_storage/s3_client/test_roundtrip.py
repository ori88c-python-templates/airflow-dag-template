"""Create a bucket on MinIO, write an object, and read it back."""

from pathlib import Path
from typing import Final

from app.clients import S3Client
from app.logger import LogManager
from tests.integration.helpers import MinioStore, load_minio_fetch_config

_KEY: Final = "issues/probe.bin"
_BODY: Final = b"csv-bytes"


def test_create_upload_and_download_roundtrip(
    tmp_path: Path,
    log_manager: LogManager,
    minio_store: MinioStore,
) -> None:
    """The bucket can be created twice, and the downloaded bytes match the upload."""
    config = load_minio_fetch_config(
        tmp_path / "settings.env",
        minio_store,
        tmp_path / "work",
    ).object_storage
    source = tmp_path / "object.bin"
    source.write_bytes(_BODY)
    destination = tmp_path / "back.bin"
    client = S3Client(config, log_manager.get_child_logger("S3Client"))
    client.start()
    try:
        client.create_bucket(config.RAW_BUCKET)
        client.create_bucket(config.RAW_BUCKET)
        client.upload_file(source, config.RAW_BUCKET, _KEY)
        client.download_file(config.RAW_BUCKET, _KEY, destination)
    finally:
        client.stop()

    assert destination.read_bytes() == _BODY
