"""Daily statistics group by the UTC date and keep an unrounded average."""

import csv
from pathlib import Path
from typing import Final

from app.clients import DuckDbClient
from app.logger import LogManager
from app.services import IssueDailyStats, IssueWorkspace

_HEADER: Final = "issue_number,created_at,state,comments,labels\n"
_ROWS: Final = (
    "1,2026-12-03T12:00:00+00:00,closed,4,[]\n"
    "2,2026-12-03T23:30:00+00:00,open,1,[]\n"
    "3,2026-12-03T23:40:00+00:00,open,2,[]\n"
    "4,2026-12-04T00:10:00+00:00,closed,4,[]\n"
)


def _stats(tmp_path: Path, log_manager: LogManager, client: DuckDbClient) -> IssueDailyStats:
    """Build the service over ``tmp_path``.

    Args:
        tmp_path: Workspace directory.
        log_manager: Source of the child logger.
        client: Started DuckDB client.

    Returns:
        The service under test.
    """
    return IssueDailyStats(
        client,
        IssueWorkspace(tmp_path, log_manager.get_child_logger("IssueWorkspace")),
        log_manager.get_child_logger("IssueDailyStats"),
    )


def test_rows_are_grouped_by_utc_date_and_state_with_an_unrounded_average(
    tmp_path: Path,
    log_manager: LogManager,
) -> None:
    """A timestamp before UTC midnight stays on that date, and 1 and 2 average to 1.5."""
    source = tmp_path / "raw_issues.csv"
    source.write_text(_HEADER + _ROWS, encoding="utf-8")
    client = DuckDbClient(log_manager.get_child_logger("DuckDbClient"))
    client.start()
    try:
        output = _stats(tmp_path, log_manager, client).aggregate(source)
    finally:
        client.stop()

    with output.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["created_date"] for row in rows] == ["2026-12-03", "2026-12-03", "2026-12-04"]
    assert [row["state"] for row in rows] == ["closed", "open", "closed"]
    assert rows[1]["issue_count"] == "2"
    assert rows[1]["total_comments"] == "3"
    assert rows[1]["avg_comments"] == "1.5"
    assert rows[0]["avg_comments"] == "4.0"


def test_a_header_only_file_stays_header_only(tmp_path: Path, log_manager: LogManager) -> None:
    """No data rows still produce the statistics header."""
    source = tmp_path / "raw_issues.csv"
    source.write_text(_HEADER, encoding="utf-8")
    client = DuckDbClient(log_manager.get_child_logger("DuckDbClient"))
    client.start()
    try:
        output = _stats(tmp_path, log_manager, client).aggregate(source)
    finally:
        client.stop()

    assert output.read_text(encoding="utf-8") == (
        "created_date,state,issue_count,total_comments,avg_comments\n"
    )
