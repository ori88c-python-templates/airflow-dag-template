"""The aggregate task starts its clients and tears them down."""

from io import BytesIO
from pathlib import Path

from app.lifecycle.github_issues import create_aggregate_task_runner
from app.models import StoredObject
from app.task_runner.github_issues import AggregateTaskRunner
from tests.load_task_config import fetch_settings_env, load_aggregate_task_config
from tests.log_records import read_messages

_RAW_OBJECT: StoredObject = {
    "bucket": "github-raw",
    "key": "issues/apache-airflow/manual__2026-12-03T00-00-00.csv",
}
_STARTED = [
    "lifecycle.task_runner.creating",
    "lifecycle.task_state.building",
    "lifecycle.resources.initializing",
    "s3.starting",
    "s3.started",
    "duckdb.starting",
    "duckdb.started",
]
_STOPPED = [
    "lifecycle.resources.tearing_down",
    "duckdb.stopping",
    "duckdb.stopped",
    "s3.stopping",
    "s3.stopped",
]


class _S3:
    """Boto3 double. Download writes a header-only CSV. Upload and close succeed."""

    def head_bucket(self, **_kwargs: object) -> None:
        """Accept a head.

        Args:
            **_kwargs: Boto3 arguments. Ignored.
        """

    def create_bucket(self, **_kwargs: object) -> None:
        """Accept a create.

        Args:
            **_kwargs: Boto3 arguments. Ignored.
        """

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        """Write a header-only raw CSV at the requested path.

        Args:
            bucket: Ignored.
            key: Ignored.
            filename: Local path the client was asked to fill.
        """
        del bucket, key
        Path(filename).write_text(
            "issue_number,created_at,state,comments,labels\n",
            encoding="utf-8",
        )

    def upload_file(self, filename: str, bucket: str, key: str) -> None:
        """Accept an upload.

        Args:
            filename: Ignored.
            bucket: Ignored.
            key: Ignored.
        """
        del filename, bucket, key

    def close(self) -> None:
        """Accept shutdown."""


class _Connection:
    """DuckDB double. ``execute`` writes the output header the SQL would have written."""

    def execute(self, _sql: str, parameters: list[object] | None = None) -> _Connection:
        """Write a header-only statistics CSV when the statement has an output path.

        Args:
            _sql: Ignored.
            parameters: Bound values. The second one is the output path.

        Returns:
            This connection.
        """
        if parameters is not None and len(parameters) > 1:
            Path(str(parameters[1])).write_text(
                "created_date,state,issue_count,total_comments,avg_comments\n",
                encoding="utf-8",
            )
        return self

    def close(self) -> None:
        """Accept shutdown."""


async def test_context_starts_clients_and_tears_them_down(
    sink: BytesIO,
    tmp_path: Path,
) -> None:
    """Startup opens S3 then DuckDB, ``run`` returns, and teardown closes them.

    Args:
        sink: Buffer that receives the lifecycle records.
        tmp_path: Directory whose env file and temp dir stay off the machine temp.
    """
    workspace = tmp_path / "workspace"
    env_file = tmp_path / "settings.env"
    env_file.write_text(
        fetch_settings_env(f"GITHUB_ISSUES__TEMP_DIR={workspace.as_posix()}"),
        encoding="utf-8",
    )

    async with create_aggregate_task_runner(
        config=load_aggregate_task_config(env_file),
        stream=sink,
        s3=_S3(),
        duckdb_connection=_Connection(),  # pyright: ignore[reportArgumentType]
        install_process_logging=False,
    ) as task_runner:
        assert isinstance(task_runner, AggregateTaskRunner)
        await task_runner.run(_RAW_OBJECT)

    messages = read_messages(sink)
    assert messages[: len(_STARTED)] == _STARTED
    assert messages[-len(_STOPPED) :] == _STOPPED
