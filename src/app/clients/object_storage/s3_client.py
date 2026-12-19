"""Wrapper around a boto3 S3 client with explicit lifecycle hooks."""

from pathlib import Path
from typing import Final, Protocol, cast
from urllib.parse import urlparse

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from structlog.typing import FilteringBoundLogger

from app.config import ObjectStorageConfig

_AWS_US_EAST_1: Final = "us-east-1"
_ALREADY_OWNED: Final = "BucketAlreadyOwnedByYou"


class S3Api(Protocol):
    """The boto3 operations this client uses.

    A protocol rather than the generated client type: ``boto3.client`` has no usable
    return type, and tests inject a double that is not that class.
    """

    def head_bucket(self, **kwargs: object) -> object:
        """Check that a bucket exists.

        Args:
            **kwargs: Boto3 arguments. This client passes ``Bucket``.
        """
        ...

    def create_bucket(self, **kwargs: object) -> object:
        """Create a bucket.

        Args:
            **kwargs: Boto3 arguments. ``us-east-1`` omits ``CreateBucketConfiguration``.
        """
        ...

    def upload_file(self, filename: str, bucket: str, key: str) -> object:
        """Upload a local file.

        Args:
            filename: Local path.
            bucket: Destination bucket.
            key: Object key.
        """
        ...

    def download_file(self, bucket: str, key: str, filename: str) -> object:
        """Download an object onto a local path.

        Args:
            bucket: Source bucket.
            key: Object key.
            filename: Local path.
        """
        ...

    def close(self) -> None:
        """Release the client."""
        ...


class S3Client:
    """Owns one boto3 S3 client for the run.

    Construction does not talk to the network. ``start`` builds the client, which is
    why it runs in the composition root's init rather than in ``__init__``. The boto3
    calls are synchronous and block the caller until they return.
    """

    def __init__(
        self,
        config: ObjectStorageConfig,
        logger: FilteringBoundLogger,
        *,
        s3: S3Api | None = None,
    ) -> None:
        """Store the settings and the injected logger. Does not connect.

        Args:
            config: Endpoint, credentials, region, and addressing style. The keys are
                consumed when the client is built and never logged.
            logger: Child logger named after this class.
            s3: Pre-built boto3 client. Production leaves this unset; tests pass a
                double so nothing calls AWS or MinIO.
        """
        self._config: Final = config
        self._logger: Final = logger
        self._s3: S3Api | None = s3
        self._started = False

    def start(self) -> None:
        """Build the boto3 client when production did not inject one.

        An injected client is kept as it is. Building the client does not open a
        socket; the first bucket call does.
        """
        endpoint = _endpoint_host(self._config)
        self._logger.info("s3.starting", endpoint=endpoint, region=self._config.REGION)
        if self._s3 is None:
            self._s3 = _build_s3(self._config)
        self._started = True
        self._logger.info("s3.started", endpoint=endpoint, region=self._config.REGION)

    def stop(self) -> None:
        """Close the client.

        Safe to call if ``start`` never ran or failed: nothing is closed until a
        client exists, and a second call closes nothing.
        """
        self._logger.info("s3.stopping")
        if self._started:
            client = self._s3
            self._s3 = None
            self._started = False
            if client is not None:
                client.close()
        self._logger.info("s3.stopped")

    def head_bucket(self, bucket: str) -> None:
        """Check that ``bucket`` exists and this client may see it.

        Args:
            bucket: Bucket name.

        Raises:
            botocore.exceptions.ClientError: If the bucket is missing or the call
                is rejected. A missing bucket is HTTP 404.
        """
        self._require_client().head_bucket(Bucket=bucket)

    def create_bucket(self, bucket: str) -> None:
        """Create ``bucket``.

        ``us-east-1`` must not send a location constraint; every other region must.
        A bucket this account already owns is treated as success so a retry of the
        create-buckets task is safe.

        Args:
            bucket: Bucket name.
        """
        client = self._require_client()
        region = self._config.REGION
        try:
            if region == _AWS_US_EAST_1:
                client.create_bucket(Bucket=bucket)
            else:
                client.create_bucket(
                    Bucket=bucket,
                    CreateBucketConfiguration={"LocationConstraint": region},
                )
        except ClientError as exc:
            if _error_code(exc) == _ALREADY_OWNED:
                self._logger.info("s3.bucket.already_exists", bucket=bucket)
                return
            raise
        self._logger.info("s3.bucket.created", bucket=bucket)

    def upload_file(self, path: Path, bucket: str, key: str) -> None:
        """Upload ``path`` to ``bucket`` at ``key``.

        Args:
            path: Local file to upload.
            bucket: Destination bucket.
            key: Object key. A second upload of the same key replaces the object.
        """
        self._require_client().upload_file(str(path), bucket, key)
        self._logger.info("s3.object.uploaded", bucket=bucket, key=key)

    def download_file(self, bucket: str, key: str, path: Path) -> None:
        """Download ``bucket``/``key`` onto ``path``.

        The parent directory must already exist. The key is not interpreted.

        Args:
            bucket: Source bucket.
            key: Object key.
            path: Local file to write. Replaced when it already exists.
        """
        self._require_client().download_file(bucket, key, str(path))
        self._logger.info("s3.object.downloaded", bucket=bucket, key=key)

    def _require_client(self) -> S3Api:
        """Return the started boto3 client.

        Returns:
            The client built or injected during ``start``.

        Raises:
            RuntimeError: If a bucket call runs before ``start``.
        """
        if not self._started or self._s3 is None:
            raise RuntimeError("S3Client.start() must run before a bucket call.")
        return self._s3


def _build_s3(config: ObjectStorageConfig) -> S3Api:
    """Build the production boto3 client from configuration.

    Args:
        config: Endpoint, credentials, region, and addressing style.

    Returns:
        A boto3 S3 client that has not been used yet.
    """
    # boto3.client's overload set includes untyped services, so the "s3" result is
    # partially unknown even with the S3 stubs installed.
    client = boto3.client(  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        "s3",
        aws_access_key_id=config.ACCESS_KEY_ID.get_secret_value(),
        aws_secret_access_key=config.SECRET_ACCESS_KEY.get_secret_value(),
        region_name=config.REGION,
        endpoint_url=None if config.ENDPOINT_URL is None else str(config.ENDPOINT_URL),
        config=Config(s3={"addressing_style": "path"}) if config.USE_PATH_STYLE else None,
    )
    return cast(S3Api, client)


def _endpoint_host(config: ObjectStorageConfig) -> str:
    """Return a host safe to log, or ``aws`` when no custom endpoint is set.

    Args:
        config: Storage settings. The secret keys are not read.

    Returns:
        The endpoint hostname, or ``aws``.
    """
    if config.ENDPOINT_URL is None:
        return "aws"
    return urlparse(str(config.ENDPOINT_URL)).netloc or "aws"


def _error_code(exc: ClientError) -> str:
    """Return the S3 error code from a ``ClientError``.

    Args:
        exc: The rejected call.

    Returns:
        The ``Error.Code`` string, or an empty string when the body has none.
    """
    error = exc.response.get("Error", {})
    code = error.get("Code", "")
    return str(code)
