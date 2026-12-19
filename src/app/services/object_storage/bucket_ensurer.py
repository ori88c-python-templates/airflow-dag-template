"""Create the raw and processed buckets when they are missing."""

from typing import Final

from botocore.exceptions import ClientError
from structlog.typing import FilteringBoundLogger

from app.clients import S3Client

_MISSING_BUCKET: Final = frozenset({"404", "NoSuchBucket", "NotFound"})
_NOT_FOUND_STATUS: Final = 404


class BucketEnsurer:
    """Make the configured buckets exist before any task writes to them.

    ``head_bucket`` then ``create_bucket`` is idempotent. A bucket that already exists
    is left alone. A 403 is not treated as missing: the credentials may be wrong, or
    the bucket may belong to someone else.
    """

    def __init__(
        self,
        s3_client: S3Client,
        raw_bucket: str,
        processed_bucket: str,
        logger: FilteringBoundLogger,
    ) -> None:
        """Store the client, the two bucket names, and the injected logger.

        Args:
            s3_client: Already-started client.
            raw_bucket: Bucket the fetch task uploads to.
            processed_bucket: Bucket the aggregate task will upload to.
            logger: Child logger named after this class.
        """
        self._s3_client: Final = s3_client
        self._raw_bucket: Final = raw_bucket
        self._processed_bucket: Final = processed_bucket
        self._logger: Final = logger

    def ensure_raw_bucket(self) -> None:
        """Create the raw bucket when it is missing."""
        self._ensure(self._raw_bucket)

    def ensure_processed_bucket(self) -> None:
        """Create the processed bucket when it is missing."""
        self._ensure(self._processed_bucket)

    def _ensure(self, bucket: str) -> None:
        """Create ``bucket`` when ``head_bucket`` says it is missing.

        Args:
            bucket: Bucket name from configuration.

        Raises:
            botocore.exceptions.ClientError: If the head or create call fails for a
                reason other than the bucket being absent or already owned.
        """
        try:
            self._s3_client.head_bucket(bucket)
        except ClientError as exc:
            if not _is_missing(exc):
                raise
            self._logger.info("object_storage.bucket.missing", bucket=bucket)
            self._s3_client.create_bucket(bucket)
            return
        self._logger.info("object_storage.bucket.present", bucket=bucket)


def _is_missing(exc: ClientError) -> bool:
    """Return whether ``exc`` means the bucket does not exist.

    Args:
        exc: The rejected ``head_bucket`` call.

    Returns:
        True for HTTP 404 and the S3 not-found codes. A 403 is not missing.
    """
    error = exc.response.get("Error", {})
    code = str(error.get("Code", ""))
    status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return status == _NOT_FOUND_STATUS or code in _MISSING_BUCKET
