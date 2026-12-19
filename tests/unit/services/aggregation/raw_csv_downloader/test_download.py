"""The downloader writes the raw object onto the workspace path."""

from pathlib import Path

from app.logger import LogManager
from app.models import StoredObject
from app.services import IssueWorkspace, RawCsvDownloader


class _S3:
    """Writes a fixed payload wherever it is asked to download."""

    def download_file(self, bucket: str, key: str, path: Path) -> None:
        """Write the bucket and key into the file so the test can read them back.

        Args:
            bucket: Source bucket.
            key: Object key.
            path: Local destination.
        """
        path.write_text(f"{bucket}/{key}", encoding="utf-8")


def test_download_returns_the_workspace_raw_csv(tmp_path: Path, log_manager: LogManager) -> None:
    """The returned path is ``raw_issues.csv`` and holds the downloaded bytes."""
    workspace = IssueWorkspace(tmp_path, log_manager.get_child_logger("IssueWorkspace"))
    workspace.clear()
    downloader = RawCsvDownloader(
        _S3(),  # pyright: ignore[reportArgumentType]
        workspace,
        log_manager.get_child_logger("RawCsvDownloader"),
    )
    raw: StoredObject = {"bucket": "github-raw", "key": "issues/apache-airflow/run.csv"}

    path = downloader.download(raw)

    assert path == tmp_path / "raw_issues.csv"
    assert path.read_text(encoding="utf-8") == "github-raw/issues/apache-airflow/run.csv"
