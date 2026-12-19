"""Shared MinIO settings for the integration tests."""

from pathlib import Path
from typing import NamedTuple

from app.config.github_issues import AggregateTaskConfig, FetchTaskConfig
from tests.load_task_config import load_aggregate_task_config, load_fetch_task_config


class MinioStore(NamedTuple):
    """One running MinIO and the bucket names the tasks use.

    Attributes:
        endpoint: S3 API URL, including the scheme.
        access_key: Access key the container was started with.
        secret_key: Secret key the container was started with.
        raw_bucket: Bucket the fetch task uploads to.
        processed_bucket: Bucket the aggregate task uploads to.
    """

    endpoint: str
    access_key: str
    secret_key: str
    raw_bucket: str
    processed_bucket: str


def write_task_env(path: Path, store: MinioStore, temp_dir: Path) -> None:
    """Write a dotenv file that points a task at ``store`` and ``temp_dir``.

    Args:
        path: Destination dotenv file.
        store: The running MinIO.
        temp_dir: Directory the task may clear. The caller owns it.
    """
    path.write_text(
        "\n".join(
            (
                f"OBJECT_STORAGE__ENDPOINT_URL={store.endpoint}",
                f"OBJECT_STORAGE__ACCESS_KEY_ID={store.access_key}",
                f"OBJECT_STORAGE__SECRET_ACCESS_KEY={store.secret_key}",
                "OBJECT_STORAGE__REGION=us-east-1",
                "OBJECT_STORAGE__USE_PATH_STYLE=true",
                f"OBJECT_STORAGE__RAW_BUCKET={store.raw_bucket}",
                f"OBJECT_STORAGE__PROCESSED_BUCKET={store.processed_bucket}",
                f"GITHUB_ISSUES__TEMP_DIR={temp_dir.as_posix()}",
                "",
            )
        ),
        encoding="utf-8",
    )


def load_minio_fetch_config(path: Path, store: MinioStore, temp_dir: Path) -> FetchTaskConfig:
    """Load fetch settings aimed at ``store``.

    Args:
        path: Env file to write and then read.
        store: The running MinIO.
        temp_dir: Directory the fetch task may clear.

    Returns:
        The validated fetch configuration.
    """
    write_task_env(path, store, temp_dir)
    return load_fetch_task_config(path)


def load_minio_aggregate_config(
    path: Path,
    store: MinioStore,
    temp_dir: Path,
) -> AggregateTaskConfig:
    """Load aggregate settings aimed at ``store``.

    Args:
        path: Env file to write and then read.
        store: The running MinIO.
        temp_dir: Directory the aggregate task may clear.

    Returns:
        The validated aggregate configuration.
    """
    write_task_env(path, store, temp_dir)
    return load_aggregate_task_config(path)
