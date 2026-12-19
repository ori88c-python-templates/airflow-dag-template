"""The fetch factory uploads the issues CSV to MinIO and deletes the temp file."""

import csv
from io import BytesIO
from pathlib import Path
from typing import Final

from app.clients import S3Client
from app.lifecycle.github_issues import create_fetch_task_runner
from app.logger import LogManager
from tests.fake_github_search import github_issue, mock_github
from tests.integration.helpers import MinioStore, load_minio_fetch_config

_KEY: Final = "issues/pallets-flask/manual__2026-12-03T00-00-00.csv"


async def test_run_uploads_the_csv_and_removes_the_temp_file(
    tmp_path: Path,
    log_manager: LogManager,
    sink: BytesIO,
    minio_store: MinioStore,
) -> None:
    """The returned object is the issues CSV, and ``issues.csv`` is gone."""
    work = tmp_path / "work"
    config = load_minio_fetch_config(tmp_path / "settings.env", minio_store, work)
    setup = S3Client(config.object_storage, log_manager.get_child_logger("S3Client"))
    setup.start()
    try:
        setup.create_bucket(config.object_storage.RAW_BUCKET)
    finally:
        setup.stop()
    github = mock_github(
        issues=[github_issue(number=7, state="open", comments=2, labels=["bug"])],
    ).github

    async with create_fetch_task_runner(
        dag_run_id="manual__2026-12-03T00-00-00",
        config=config,
        stream=sink,
        github=github,
        install_process_logging=False,
    ) as task_runner:
        stored = await task_runner.run()

    assert stored == {"bucket": config.object_storage.RAW_BUCKET, "key": _KEY}
    assert work.is_dir()
    assert not (work / "issues.csv").exists()

    downloaded = tmp_path / "downloaded.csv"
    reader = S3Client(config.object_storage, log_manager.get_child_logger("S3Client"))
    reader.start()
    try:
        reader.download_file(stored["bucket"], stored["key"], downloaded)
    finally:
        reader.stop()
    with downloaded.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["issue_number", "created_at", "state", "comments", "labels"]
    assert rows[1][0] == "7"
    assert rows[1][2] == "open"
    assert rows[1][3] == "2"
    assert rows[1][4] == '["bug"]'
