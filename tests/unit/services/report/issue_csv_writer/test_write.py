"""``write`` emits the five columns, a UTC timestamp, and JSON labels."""

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Final

from app.logger import LogManager
from app.models import GithubIssueInfo
from app.services import IssueCsvWriter

_ISSUE: Final = GithubIssueInfo(
    issue_number=7,
    created_at=datetime(2026, 12, 3, 22, 30, tzinfo=timezone(timedelta(hours=2))),
    state="open",
    comments=3,
    labels=("bug", "needs, review"),
)


def test_write_emits_columns_utc_timestamp_and_json_labels(
    tmp_path: Path,
    log_manager: LogManager,
) -> None:
    """One issue becomes one CSV row, and a ``+02:00`` timestamp is stored as UTC."""
    writer = IssueCsvWriter(tmp_path, log_manager.get_child_logger("IssueCsvWriter"))

    path = writer.write([_ISSUE])

    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["issue_number", "created_at", "state", "comments", "labels"]
    assert rows[1][:4] == ["7", "2026-12-03T20:30:00+00:00", "open", "3"]
    assert json.loads(rows[1][4]) == ["bug", "needs, review"]


def test_empty_issue_list_still_writes_the_header(
    tmp_path: Path,
    log_manager: LogManager,
) -> None:
    """No issues is still a CSV the uploader can send."""
    writer = IssueCsvWriter(tmp_path, log_manager.get_child_logger("IssueCsvWriter"))

    path = writer.write([])

    assert path.read_text(encoding="utf-8") == "issue_number,created_at,state,comments,labels\n"
