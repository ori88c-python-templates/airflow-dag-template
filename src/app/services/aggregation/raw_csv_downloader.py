"""Download the raw issues object into the aggregate workspace."""

from pathlib import Path
from typing import Final

from structlog.typing import FilteringBoundLogger

from app.clients import S3Client
from app.models import StoredObject
from app.services.aggregation.issue_workspace import IssueWorkspace


class RawCsvDownloader:
    """Copy the raw object onto ``raw_issues.csv``.

    The key is not interpreted. The workspace directory must already exist, which
    ``IssueWorkspace.clear`` guarantees when the runner calls it first.
    """

    def __init__(
        self,
        s3_client: S3Client,
        workspace: IssueWorkspace,
        logger: FilteringBoundLogger,
    ) -> None:
        """Store the client, the workspace, and the injected logger.

        Args:
            s3_client: Already-started client.
            workspace: Supplies the local path.
            logger: Child logger named after this class.
        """
        self._s3_client: Final = s3_client
        self._workspace: Final = workspace
        self._logger: Final = logger

    def download(self, raw_object: StoredObject) -> Path:
        """Download ``raw_object`` onto the workspace file.

        Args:
            raw_object: Bucket and key returned by the fetch task.

        Returns:
            The local CSV path.
        """
        path = self._workspace.raw_csv_path()
        self._s3_client.download_file(raw_object["bucket"], raw_object["key"], path)
        self._logger.info(
            "raw_csv.downloaded",
            bucket=raw_object["bucket"],
            key=raw_object["key"],
            path=path.as_posix(),
        )
        return path
