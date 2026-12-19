"""Aggregate the raw issues CSV into one row per UTC date and state."""

from pathlib import Path
from typing import Final

from structlog.typing import FilteringBoundLogger

from app.clients import DuckDbClient
from app.services.aggregation.issue_workspace import IssueWorkspace

_AGGREGATE_SQL: Final = """
COPY (
  SELECT
    CAST(timezone('UTC', CAST(created_at AS TIMESTAMPTZ)) AS DATE) AS created_date,
    state,
    COUNT(*) AS issue_count,
    SUM(comments) AS total_comments,
    AVG(comments) AS avg_comments
  FROM read_csv(
    ?,
    header = true,
    columns = {
      'issue_number': 'BIGINT',
      'created_at': 'VARCHAR',
      'state': 'VARCHAR',
      'comments': 'BIGINT',
      'labels': 'VARCHAR'
    }
  )
  GROUP BY 1, 2
  ORDER BY 1, 2
) TO ? (HEADER, DELIMITER ',')
"""


class IssueDailyStats:
    """Turn the raw issues CSV into the daily statistics CSV.

    ``created_at`` is read as text and cast to a UTC timestamp before the date is
    taken, so the date is the UTC day. ``avg_comments`` is DuckDB's unrounded
    average. A header-only source still writes the output header and no data rows.
    """

    def __init__(
        self,
        duckdb_client: DuckDbClient,
        workspace: IssueWorkspace,
        logger: FilteringBoundLogger,
    ) -> None:
        """Store the client, the workspace, and the injected logger.

        Args:
            duckdb_client: Already-started client.
            workspace: Supplies the output path.
            logger: Child logger named after this class.
        """
        self._duckdb_client: Final = duckdb_client
        self._workspace: Final = workspace
        self._logger: Final = logger

    def aggregate(self, source: Path) -> Path:
        """Write the daily statistics for ``source``.

        Args:
            source: The downloaded raw CSV.

        Returns:
            The aggregated CSV path.
        """
        output = self._workspace.output_csv_path()
        self._duckdb_client.execute(_AGGREGATE_SQL, [str(source), str(output)])
        self._logger.info(
            "issue_daily_stats.written",
            source=source.as_posix(),
            path=output.as_posix(),
        )
        return output
