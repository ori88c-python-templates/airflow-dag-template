"""Open the fetch task runner with logs captured in the shared ``sink``."""

from io import BytesIO
from pathlib import Path

import pytest

from app.lifecycle.github_issues import create_fetch_task_runner
from tests.fake_github_search import mock_github
from tests.load_task_config import fetch_settings_env, load_fetch_task_config
from tests.unit.lifecycle.lifecycle_manager.helpers import OpenFetchTaskRunner


class _FakeS3:
    """Boto3 double whose upload and close succeed without a network call."""

    def head_bucket(self, **_kwargs: object) -> None:
        """Accept a head.

        Args:
            **_kwargs: Boto3 arguments. Ignored.
        """

    def create_bucket(self, **_kwargs: object) -> None:
        """Accept a create.

        Args:
            **_kwargs: Boto3 arguments. Ignored.
        """

    def upload_file(self, filename: str, bucket: str, key: str) -> None:
        """Accept an upload.

        Args:
            filename: Local path the client would upload.
            bucket: Destination bucket.
            key: Object key.
        """
        del filename, bucket, key

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        """Accept a download.

        Args:
            bucket: Source bucket. Ignored.
            key: Object key. Ignored.
            filename: Local path. Ignored.
        """
        del bucket, key, filename

    def close(self) -> None:
        """Accept the client's shutdown close."""


@pytest.fixture
def open_fetch_task_runner(sink: BytesIO, tmp_path: Path) -> OpenFetchTaskRunner:
    """Provide the fetch task's context manager, wired like production except its seams.

    The GitHub SDK is a mock transport. The object store is an in-memory double.
    Both clients are still constructed inside the factory, with that factory's
    child loggers.

    Args:
        sink: Buffer that receives every record the run emits.
        tmp_path: Directory whose env file keeps the test off a developer's ``.env``.

    Returns:
        A zero-argument callable that enters ``create_fetch_task_runner`` with a fixed
        DagRun id.
    """
    env_file = tmp_path / "settings.env"
    env_file.write_text(
        fetch_settings_env(f"GITHUB_ISSUES__TEMP_DIR={tmp_path.as_posix()}"),
        encoding="utf-8",
    )
    config = load_fetch_task_config(env_file)
    github = mock_github().github
    return lambda: create_fetch_task_runner(
        dag_run_id="manual__2026-12-03T00-00-00",
        config=config,
        stream=sink,
        github=github,
        s3=_FakeS3(),
        install_process_logging=False,
    )
