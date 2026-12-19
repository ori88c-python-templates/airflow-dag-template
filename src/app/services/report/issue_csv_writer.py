"""Write fetched issues to a temporary CSV file."""

import csv
import json
import shutil
from collections.abc import Sequence
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from typing import Final

from structlog.typing import FilteringBoundLogger

from app.models import GithubIssueInfo

_COLUMNS: Final = ("issue_number", "created_at", "state", "comments", "labels")
_LINE_TERMINATOR: Final = "\n"
_FILE_NAME: Final = "issues.csv"


class IssueCsvWriter:
    """Write issues to one configured directory.

    ``clear`` removes leftovers from a crashed run. ``write`` then replaces
    ``issues.csv``. The uploader deletes that file after a successful upload and
    leaves the directory in place.
    """

    def __init__(self, directory: Path, logger: FilteringBoundLogger) -> None:
        """Store the directory and the injected logger.

        Args:
            directory: Absolute directory for the CSV. Created by ``clear`` when missing.
            logger: Child logger named after this class.
        """
        self._directory: Final = directory
        self._logger: Final = logger

    def clear(self) -> None:
        """Create the directory and delete everything inside it.

        The directory itself stays, so the next ``write`` has a stable path.
        """
        _clear_directory(self._directory)
        self._logger.info("issue_csv.cleared", path=self._directory.as_posix())

    def write(self, issues: Sequence[GithubIssueInfo]) -> Path:
        """Replace ``issues.csv`` in the configured directory.

        An empty sequence still writes the header, so the upload always has a file.

        Args:
            issues: Issues already filtered and capped by the adapter.

        Returns:
            The CSV path.
        """
        self._directory.mkdir(parents=True, exist_ok=True)
        path = self._directory / _FILE_NAME
        path.write_bytes(_render(issues).encode("utf-8"))
        self._logger.info("issue_csv.written", path=path.as_posix(), issues=len(issues))
        return path


def _clear_directory(directory: Path) -> None:
    """Create ``directory`` and remove every child.

    Args:
        directory: The configured temp directory. It is not deleted.
    """
    directory.mkdir(parents=True, exist_ok=True)
    for child in directory.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()


def _render(issues: Sequence[GithubIssueInfo]) -> str:
    """Format the issues as CSV text.

    Built in memory and then written as UTF-8 bytes, so the line endings are LF on
    Windows and Linux. Label names are one JSON array, so a comma inside a name stays
    inside that quoted field.

    Args:
        issues: Issues to write. May be empty.

    Returns:
        The header and one row per issue, each ending in a newline.
    """
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, lineterminator=_LINE_TERMINATOR)
    writer.writerow(_COLUMNS)
    writer.writerows(
        (
            issue.issue_number,
            _created_at(issue.created_at),
            issue.state,
            issue.comments,
            json.dumps(list(issue.labels), separators=(",", ":")),
        )
        for issue in issues
    )
    return buffer.getvalue()


def _created_at(created_at: datetime) -> str:
    """Format a creation timestamp as UTC ISO-8601.

    Args:
        created_at: Aware or naive timestamp. Naive values are treated as UTC.

    Returns:
        An ISO-8601 string with a UTC offset.
    """
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    return created_at.astimezone(UTC).isoformat()
