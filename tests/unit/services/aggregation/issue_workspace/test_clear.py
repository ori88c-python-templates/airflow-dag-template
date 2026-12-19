"""Clearing the workspace removes children and keeps the directory."""

from pathlib import Path

from app.logger import LogManager
from app.services import IssueWorkspace


def test_clear_removes_a_file_and_a_subdirectory(tmp_path: Path, log_manager: LogManager) -> None:
    """Both kinds of leftover disappear. The directory remains."""
    (tmp_path / "raw_issues.csv").write_text("old", encoding="utf-8")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "note.txt").write_text("x", encoding="utf-8")
    workspace = IssueWorkspace(tmp_path, log_manager.get_child_logger("IssueWorkspace"))

    workspace.clear()

    assert tmp_path.is_dir()
    assert list(tmp_path.iterdir()) == []
    assert workspace.raw_csv_path() == tmp_path / "raw_issues.csv"
    assert workspace.output_csv_path() == tmp_path / "daily_stats.csv"
