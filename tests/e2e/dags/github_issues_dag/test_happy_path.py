"""One happy-path DagRun of the GitHub-issues DAG against live GitHub and MinIO."""

import csv
import re
from pathlib import Path
from typing import Final

import pytest

from app.clients import S3Client
from app.config import ObjectStorageConfig
from tests.e2e.dags.github_issues_dag.dag_test_process import DagTestWorkspace, run_dag_test

# Airflow's database models require fcntl. Skip before requesting any fixtures.
pytest.importorskip("fcntl")

_UNSAFE_KEY_CHARACTER: Final = re.compile(r"[^A-Za-z0-9._-]")
_OWNER_REPO: Final = "pallets-flask"
_RAW_HEADER: Final = ["issue_number", "created_at", "state", "comments", "labels"]
_PROCESSED_HEADER: Final = [
    "created_date",
    "state",
    "issue_count",
    "total_comments",
    "avg_comments",
]


def test_github_issues_dag_run_succeeds_and_writes_both_objects(
    airflow_workspace: DagTestWorkspace,
    e2e_storage: ObjectStorageConfig,
    s3_reader: S3Client,
    tmp_path: Path,
) -> None:
    """DagRun succeeds and both CSVs are in MinIO with a header and a data row."""
    dag_run = run_dag_test(airflow_workspace)
    assert dag_run.state == "success", airflow_workspace.read_log()

    raw_rows = _download_csv(
        s3_reader, e2e_storage.RAW_BUCKET, _csv_key("issues", dag_run.run_id), tmp_path / "raw.csv"
    )
    assert len(raw_rows) >= 2
    assert raw_rows[0] == _RAW_HEADER

    processed_rows = _download_csv(
        s3_reader,
        e2e_storage.PROCESSED_BUCKET,
        _csv_key("issue-daily-stats", dag_run.run_id),
        tmp_path / "processed.csv",
    )
    assert len(processed_rows) >= 2
    assert processed_rows[0] == _PROCESSED_HEADER


def _download_csv(reader: S3Client, bucket: str, key: str, path: Path) -> list[list[str]]:
    """Download an object through the started reader and parse its CSV rows."""
    reader.download_file(bucket, key, path)
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def _csv_key(prefix: str, run_id: str) -> str:
    """Derive the expected demo CSV key from the unmodified Airflow run ID.

    Args:
        prefix: ``issues`` or ``issue-daily-stats``.
        run_id: The DagRun id, before key characters are replaced.

    Returns:
        The object key the uploader writes for ``pallets/flask`` and this run.
    """
    suffix = _UNSAFE_KEY_CHARACTER.sub("-", run_id)
    return f"{prefix}/{_OWNER_REPO}/{suffix}.csv"
