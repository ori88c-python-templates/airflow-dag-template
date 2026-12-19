"""The processed key is derived from the raw key, or the upload does not start."""

from pathlib import Path
from typing import NamedTuple

import pytest

from app.logger import LogManager
from app.models import StoredObject
from app.services import ProcessedObjectUploader


class _Upload(NamedTuple):
    """One recorded upload destination.

    The bucket and the key are both strings, so the record names which is which.

    Attributes:
        bucket: Destination bucket.
        key: Object key.
    """

    bucket: str
    key: str


class _S3:
    """Records uploads and can fail one."""

    def __init__(self, fail: bool = False) -> None:
        """Start with no uploads.

        Args:
            fail: When true, ``upload_file`` raises.
        """
        self.fail = fail
        self.uploads: list[_Upload] = []

    def upload_file(self, _path: Path, bucket: str, key: str) -> None:
        """Record the destination, then maybe fail.

        Args:
            _path: Ignored.
            bucket: Destination bucket.
            key: Object key.
        """
        if self.fail:
            raise RuntimeError("boom")
        self.uploads.append(_Upload(bucket, key))


def _uploader(log_manager: LogManager, s3: _S3) -> ProcessedObjectUploader:
    """Build an uploader aimed at the processed bucket.

    Args:
        log_manager: Source of the child logger.
        s3: Injected client.

    Returns:
        The uploader under test.
    """
    return ProcessedObjectUploader(
        s3,  # pyright: ignore[reportArgumentType]
        "github-processed",
        log_manager.get_child_logger("ProcessedObjectUploader"),
    )


def test_a_valid_raw_key_becomes_the_daily_stats_key(
    tmp_path: Path,
    log_manager: LogManager,
) -> None:
    """The owner-repo segment and the run id are copied. The file is deleted."""
    csv_path = tmp_path / "daily_stats.csv"
    csv_path.write_text("h\n", encoding="utf-8")
    s3 = _S3()
    raw: StoredObject = {
        "bucket": "github-raw",
        "key": "issues/apache-airflow/manual__2026-12-03T10-00-00.csv",
    }

    stored = _uploader(log_manager, s3).upload(csv_path, raw)

    assert stored == {
        "bucket": "github-processed",
        "key": "issue-daily-stats/apache-airflow/manual__2026-12-03T10-00-00.csv",
    }
    assert csv_path.exists() is False
    assert tmp_path.is_dir()


def test_another_key_shape_raises_before_upload(tmp_path: Path, log_manager: LogManager) -> None:
    """A key that is not the raw issues key never reaches the client."""
    csv_path = tmp_path / "daily_stats.csv"
    csv_path.write_text("h\n", encoding="utf-8")
    s3 = _S3()
    raw: StoredObject = {"bucket": "github-raw", "key": "other/file.csv"}

    with pytest.raises(ValueError, match="issues/"):
        _uploader(log_manager, s3).upload(csv_path, raw)

    assert s3.uploads == []
    assert csv_path.read_text(encoding="utf-8") == "h\n"


def test_a_failed_upload_leaves_the_file(tmp_path: Path, log_manager: LogManager) -> None:
    """The CSV remains when the client raises."""
    csv_path = tmp_path / "daily_stats.csv"
    csv_path.write_text("h\n", encoding="utf-8")
    raw: StoredObject = {"bucket": "github-raw", "key": "issues/apache-airflow/run.csv"}

    with pytest.raises(RuntimeError, match="boom"):
        _uploader(log_manager, _S3(fail=True)).upload(csv_path, raw)

    assert csv_path.read_text(encoding="utf-8") == "h\n"
