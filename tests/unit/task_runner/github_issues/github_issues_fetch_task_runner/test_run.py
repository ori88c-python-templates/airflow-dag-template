"""The fetch runner clears, fetches, writes, then uploads."""

from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Final
from unittest.mock import AsyncMock, Mock

from app.logger import LogManager
from app.models import GithubIssueInfo, StoredObject
from app.services import GithubAdapter, IssueCsvWriter, RawObjectUploader
from app.state.github_issues import FetchTaskServices
from app.task_runner.github_issues import FetchTaskRunner
from tests.log_records import read_records

_STORED: Final[StoredObject] = {"bucket": "github-raw", "key": "issues/apache-airflow/run.csv"}
_ISSUE: Final = GithubIssueInfo(1, datetime(2026, 12, 3, tzinfo=UTC), "open", 0, ())
_CSV: Final = Path("issues.csv")


async def test_run_clears_then_fetches_then_writes_then_uploads(
    log_manager: LogManager,
    sink: BytesIO,
) -> None:
    """Each service is used once, in that order, and the upload result is returned."""
    writer = Mock(spec=IssueCsvWriter)
    adapter = AsyncMock(spec=GithubAdapter)
    uploader = Mock(spec=RawObjectUploader)
    order: list[str] = []

    def clear() -> None:
        order.append("clear")

    async def fetch() -> list[GithubIssueInfo]:
        order.append("fetch")
        return [_ISSUE]

    def write(issues: list[GithubIssueInfo]) -> Path:
        order.append("write")
        assert issues == [_ISSUE]
        return _CSV

    def upload(path: Path) -> StoredObject:
        order.append("upload")
        assert path == _CSV
        return _STORED

    writer.clear.side_effect = clear
    adapter.get_issues.side_effect = fetch
    writer.write.side_effect = write
    uploader.upload.side_effect = upload
    runner = FetchTaskRunner(
        FetchTaskServices(
            github_adapter=adapter,
            issue_csv_writer=writer,
            raw_object_uploader=uploader,
        ),
        log_manager.get_child_logger("FetchTaskRunner"),
    )

    stored = await runner.run()

    assert order == ["clear", "fetch", "write", "upload"]
    assert stored == _STORED
    assert read_records(sink) == []
