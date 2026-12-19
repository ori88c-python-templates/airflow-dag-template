"""Upload the raw issues CSV and remove the temp file after success."""

import re
from pathlib import Path
from typing import Final

from structlog.typing import FilteringBoundLogger

from app.clients import S3Client
from app.config import GithubIssuesConfig, ObjectStorageConfig
from app.models import StoredObject

_UNSAFE_KEY_CHARACTER: Final = re.compile(r"[^A-Za-z0-9._-]")


class RawObjectUploader:
    """Upload one local CSV to the raw bucket under a retry-stable key.

    The key uses the Airflow run id, sanitized. A retry of the same run overwrites
    that object instead of leaving a second one behind. The CSV is deleted only after
    the upload returns. The configured directory stays for the next run.
    """

    def __init__(
        self,
        s3_client: S3Client,
        storage: ObjectStorageConfig,
        issues: GithubIssuesConfig,
        run_id: str,
        logger: FilteringBoundLogger,
    ) -> None:
        """Store the client, the key inputs, and the injected logger.

        Args:
            s3_client: Already-started client.
            storage: Supplies the raw bucket name.
            issues: Supplies the repository owner and name used in the key.
            run_id: Airflow dag run id. Sanitized before it becomes a key segment.
            logger: Child logger named after this class.
        """
        self._s3_client: Final = s3_client
        self._bucket: Final = storage.RAW_BUCKET
        self._owner: Final = issues.OWNER
        self._repo: Final = issues.REPO
        self._run_id: Final = run_id
        self._logger: Final = logger

    def upload(self, path: Path) -> StoredObject:
        """Upload ``path`` and delete it when the upload succeeds.

        Args:
            path: CSV written by :class:`IssueCsvWriter`.

        Returns:
            The bucket and key the aggregate task will read.

        Raises:
            Exception: Any upload failure. The temp file is left in place and its
                path is logged.
        """
        key = f"issues/{self._owner}-{self._repo}/{_sanitize(self._run_id)}.csv"
        try:
            self._s3_client.upload_file(path, self._bucket, key)
        except Exception:
            self._logger.warning(
                "raw_object.upload_failed",
                path=path.as_posix(),
                bucket=self._bucket,
                key=key,
            )
            raise
        else:
            _remove_uploaded_file(path, self._logger)
            self._logger.info("raw_object.uploaded", bucket=self._bucket, key=key)
            return {"bucket": self._bucket, "key": key}


def _sanitize(run_id: str) -> str:
    """Replace characters that are awkward in an object key.

    Args:
        run_id: The raw Airflow run id, which may contain colons and plus signs.

    Returns:
        A key segment of letters, digits, dots, underscores, and hyphens.
    """
    return _UNSAFE_KEY_CHARACTER.sub("-", run_id)


def _remove_uploaded_file(path: Path, logger: FilteringBoundLogger) -> None:
    """Delete the uploaded CSV. A failure does not fail the task.

    Args:
        path: The temp CSV that was just uploaded.
        logger: Logger that records a file that could not be removed.
    """
    try:
        path.unlink()
    except OSError:
        logger.warning("raw_object.temp_file_not_removed", path=path.as_posix())
