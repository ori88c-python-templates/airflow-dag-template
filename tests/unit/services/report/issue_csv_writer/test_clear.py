"""``clear`` removes leftovers and keeps the directory."""

from pathlib import Path

from app.logger import LogManager
from app.services import IssueCsvWriter


def test_clear_deletes_children_and_keeps_the_directory(
    tmp_path: Path,
    log_manager: LogManager,
) -> None:
    """A file and a subdirectory disappear. The directory itself remains."""
    (tmp_path / "old.csv").write_text("stale", encoding="utf-8")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "note.txt").write_text("x", encoding="utf-8")
    writer = IssueCsvWriter(tmp_path, log_manager.get_child_logger("IssueCsvWriter"))

    writer.clear()

    assert tmp_path.is_dir()
    assert list(tmp_path.iterdir()) == []
