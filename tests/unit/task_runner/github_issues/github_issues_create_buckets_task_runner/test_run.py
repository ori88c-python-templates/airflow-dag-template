"""The create-buckets runner creates the raw bucket, then the processed bucket."""

from io import BytesIO
from unittest.mock import Mock

from app.logger import LogManager
from app.services import BucketEnsurer
from app.state.github_issues import CreateBucketsTaskServices
from app.task_runner.github_issues import CreateBucketsTaskRunner
from tests.log_records import read_records


async def test_run_creates_the_raw_bucket_then_the_processed_bucket(
    log_manager: LogManager,
    sink: BytesIO,
) -> None:
    """The two ensures run in that order, the runner returns nothing, and it logs nothing."""
    ensurer = Mock(spec=BucketEnsurer)
    order: list[str] = []

    def raw() -> None:
        order.append("raw")

    def processed() -> None:
        order.append("processed")

    ensurer.ensure_raw_bucket.side_effect = raw
    ensurer.ensure_processed_bucket.side_effect = processed
    runner = CreateBucketsTaskRunner(
        CreateBucketsTaskServices(bucket_ensurer=ensurer),
        log_manager.get_child_logger("CreateBucketsTaskRunner"),
    )

    result = await runner.run()

    assert result is None
    assert order == ["raw", "processed"]
    assert read_records(sink) == []
