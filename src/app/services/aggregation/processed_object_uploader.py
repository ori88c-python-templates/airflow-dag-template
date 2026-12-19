"""Upload the daily statistics CSV to the processed bucket."""

import re
from pathlib import Path
from typing import Final

from structlog.typing import FilteringBoundLogger

from app.clients import S3Client
from app.models import StoredObject

_RAW_KEY: Final = re.compile(r"^issues/([^/]+)/([^/]+)\.csv$")
_PROCESSED_PREFIX: Final = "issue-daily-stats"


class ProcessedObjectUploader:
    """Build the processed key from the raw key and upload the CSV.

    The raw key must be ``issues/{owner-repo}/{sanitized_run_id}.csv``. The
    destination is ``issue-daily-stats/{owner-repo}/{sanitized_run_id}.csv``. The
    local file is deleted only after the upload returns. The temp directory stays.
    """

    def __init__(
        self,
        s3_client: S3Client,
        processed_bucket: str,
        logger: FilteringBoundLogger,
    ) -> None:
        """Store the client, the destination bucket, and the injected logger.

        Args:
            s3_client: Already-started client.
            processed_bucket: Bucket that receives the aggregated CSV.
            logger: Child logger named after this class.
        """
        self._s3_client: Final = s3_client
        self._processed_bucket: Final = processed_bucket
        self._logger: Final = logger

    def upload(self, path: Path, raw_object: StoredObject) -> StoredObject:
        """Upload ``path`` and return its processed location.

        Args:
            path: The aggregated CSV.
            raw_object: The fetch task's object. Only its key is read.

        Returns:
            The processed bucket and key.

        Raises:
            ValueError: If the raw key is not ``issues/{owner-repo}/{run_id}.csv``.
                Raised before the upload.
            Exception: Any upload failure. The local file is left in place.
        """
        key = _processed_key(raw_object["key"])
        try:
            self._s3_client.upload_file(path, self._processed_bucket, key)
        except Exception:
            self._logger.warning(
                "processed_object.upload_failed",
                path=path.as_posix(),
                bucket=self._processed_bucket,
                key=key,
            )
            raise
        else:
            _remove_uploaded_file(path, self._logger)
            stored: StoredObject = {"bucket": self._processed_bucket, "key": key}
            self._logger.info("processed_object.uploaded", bucket=stored["bucket"], key=key)
            return stored


def _processed_key(raw_key: str) -> str:
    """Return the processed key that corresponds to ``raw_key``.

    Args:
        raw_key: The fetch task's object key.

    Returns:
        ``issue-daily-stats/{owner-repo}/{sanitized_run_id}.csv``.

    Raises:
        ValueError: If ``raw_key`` does not have the raw key shape.
    """
    match = _RAW_KEY.fullmatch(raw_key)
    if match is None:
        raise ValueError(
            f"Raw object key {raw_key!r} must be issues/{{owner-repo}}/{{run_id}}.csv."
        )
    owner_repo, run_id = match.group(1), match.group(2)
    return f"{_PROCESSED_PREFIX}/{owner_repo}/{run_id}.csv"


def _remove_uploaded_file(path: Path, logger: FilteringBoundLogger) -> None:
    """Delete the uploaded CSV. A failure does not fail the task.

    Args:
        path: The aggregated CSV that was just uploaded.
        logger: Logger that records a file that could not be removed.
    """
    try:
        path.unlink()
    except OSError:
        logger.warning("processed_object.temp_file_not_removed", path=path.as_posix())
