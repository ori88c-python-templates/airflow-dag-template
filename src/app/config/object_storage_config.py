"""Configuration for an S3-compatible object store."""

import re
from typing import Final, Self

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, model_validator

_BUCKET_NAME: Final = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")
_AWS_US_EAST_1: Final = "us-east-1"


class ObjectStorageConfig(BaseModel):
    """Credentials and bucket names for the raw and processed object stores.

    Unknown fields are rejected so a typo under ``OBJECT_STORAGE__`` fails the task
    that owns the prefix. An unset endpoint means AWS. MinIO sets the endpoint and
    turns path-style addressing on.

    Attributes:
        ENDPOINT_URL: S3 API endpoint, including the scheme. ``None`` uses the AWS
            endpoint for ``REGION``.
        ACCESS_KEY_ID: Access key. Required, and never logged.
        SECRET_ACCESS_KEY: Secret key. Required, and never logged.
        REGION: SDK region. ``us-east-1`` is the AWS default and the region MinIO
            accepts without a location constraint.
        RAW_BUCKET: Bucket the fetch task uploads the issues CSV to.
        PROCESSED_BUCKET: Bucket the aggregate task will upload its result to.
        USE_PATH_STYLE: Address buckets as ``endpoint/bucket/key``. MinIO needs this.
            AWS virtual-hosted addressing leaves it false.
    """

    model_config = ConfigDict(extra="forbid")

    ENDPOINT_URL: HttpUrl | None = None
    ACCESS_KEY_ID: SecretStr
    SECRET_ACCESS_KEY: SecretStr
    REGION: str = Field(default=_AWS_US_EAST_1, min_length=1)
    RAW_BUCKET: str = "github-raw"
    PROCESSED_BUCKET: str = "github-processed"
    USE_PATH_STYLE: bool = False

    @model_validator(mode="after")
    def _require_bucket_names(self) -> Self:
        """Reject bucket names S3 and MinIO will not accept.

        Returns:
            The validated model.

        Raises:
            ValueError: If either bucket name is not a DNS-compatible S3 name.
        """
        self._require_bucket("OBJECT_STORAGE__RAW_BUCKET", self.RAW_BUCKET)
        self._require_bucket("OBJECT_STORAGE__PROCESSED_BUCKET", self.PROCESSED_BUCKET)
        return self

    @staticmethod
    def _require_bucket(env_name: str, bucket: str) -> None:
        """Reject one bucket name.

        Args:
            env_name: Environment variable named in the error, so the failure points
                at the setting a person can change.
            bucket: The candidate name.

        Raises:
            ValueError: If ``bucket`` is not three to sixty-three characters of
                lowercase letters, digits, dots, and hyphens.
        """
        if _BUCKET_NAME.fullmatch(bucket) is None or ".." in bucket:
            raise ValueError(
                f"{env_name} must be a lowercase S3 bucket name, "
                "3-63 characters, without consecutive dots."
            )
