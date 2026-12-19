"""The aggregate factory reads a raw object from MinIO and uploads the daily statistics."""

import csv
from io import BytesIO
from pathlib import Path
from typing import Final

from app.clients import S3Client
from app.lifecycle.github_issues import create_aggregate_task_runner
from app.logger import LogManager
from tests.integration.helpers import MinioStore, load_minio_aggregate_config

_RAW_KEY: Final = "issues/apache-airflow/integration-run.csv"
_PROCESSED_KEY: Final = "issue-daily-stats/apache-airflow/integration-run.csv"
_RAW_CSV: Final = (
    "issue_number,created_at,state,comments,labels\n1,2026-12-03T10:00:00+00:00,open,2,[]\n"
)


async def test_run_uploads_the_daily_statistics(
    tmp_path: Path,
    log_manager: LogManager,
    sink: BytesIO,
    minio_store: MinioStore,
) -> None:
    """The processed object has one row for the seeded issue."""
    work = tmp_path / "work"
    config = load_minio_aggregate_config(tmp_path / "settings.env", minio_store, work)
    seed = tmp_path / "raw.csv"
    seed.write_text(_RAW_CSV, encoding="utf-8")
    setup = S3Client(config.object_storage, log_manager.get_child_logger("S3Client"))
    setup.start()
    try:
        setup.create_bucket(config.object_storage.RAW_BUCKET)
        setup.create_bucket(config.object_storage.PROCESSED_BUCKET)
        setup.upload_file(seed, config.object_storage.RAW_BUCKET, _RAW_KEY)
    finally:
        setup.stop()

    async with create_aggregate_task_runner(
        config=config,
        stream=sink,
        install_process_logging=False,
    ) as task_runner:
        stored = await task_runner.run(
            {"bucket": config.object_storage.RAW_BUCKET, "key": _RAW_KEY},
        )

    assert stored == {"bucket": config.object_storage.PROCESSED_BUCKET, "key": _PROCESSED_KEY}

    downloaded = tmp_path / "daily_stats.csv"
    reader = S3Client(config.object_storage, log_manager.get_child_logger("S3Client"))
    reader.start()
    try:
        reader.download_file(stored["bucket"], stored["key"], downloaded)
    finally:
        reader.stop()
    with downloaded.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["created_date"] == "2026-12-03"
    assert rows[0]["state"] == "open"
    assert rows[0]["issue_count"] == "1"
    assert rows[0]["total_comments"] == "2"
    assert rows[0]["avg_comments"] == "2.0"
