"""The aggregate task's temporary directory."""

import shutil
from pathlib import Path
from typing import Final

from structlog.typing import FilteringBoundLogger

_RAW_CSV_NAME: Final = "raw_issues.csv"
_OUTPUT_CSV_NAME: Final = "daily_stats.csv"


class IssueWorkspace:
    """The directory where this run downloads the raw CSV and writes the aggregate.

    The directory is the same one the fetch task uses. ``clear`` removes leftovers
    from a crashed run and leaves the directory itself in place.
    """

    def __init__(self, directory: Path, logger: FilteringBoundLogger) -> None:
        """Store the directory and the injected logger.

        Args:
            directory: Absolute temp directory from configuration.
            logger: Child logger named after this class.
        """
        self._directory: Final = directory
        self._logger: Final = logger

    def clear(self) -> None:
        """Create the directory and delete everything inside it."""
        _clear_directory(self._directory)
        self._logger.info("issue_workspace.cleared", path=self._directory.as_posix())

    def raw_csv_path(self) -> Path:
        """Return the path the raw object is downloaded to.

        Returns:
            ``raw_issues.csv`` inside the temp directory.
        """
        return self._directory / _RAW_CSV_NAME

    def output_csv_path(self) -> Path:
        """Return the path the aggregated CSV is written to.

        Returns:
            ``daily_stats.csv`` inside the temp directory.
        """
        return self._directory / _OUTPUT_CSV_NAME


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
