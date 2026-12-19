"""Demo DAG: create buckets, fetch GitHub issues, then aggregate the report."""

from airflow.sdk import dag, get_current_context, task  # pyright: ignore[reportUnknownVariableType]

from app.config.github_issues import (
    AGGREGATE_AIRFLOW_TASK_ID,
    CREATE_BUCKETS_AIRFLOW_TASK_ID,
    FETCH_AIRFLOW_TASK_ID,
    GITHUB_ISSUES_DAG_ID,
)
from app.lifecycle.github_issues import (
    create_aggregate_task_runner,
    create_buckets_task_runner,
    create_fetch_task_runner,
)
from app.models import StoredObject


def _require_dag_run_id() -> str:
    """Return the DagRun id from the Airflow task context.

    ``run_id`` is always present while a task is executing. The context type marks
    every key optional, so the access is narrowed here.

    Returns:
        The current DagRun id.

    Raises:
        RuntimeError: If the context has no DagRun id.
    """
    run_id = get_current_context()["run_id"]  # pyright: ignore[reportTypedDictNotRequiredAccess]
    if run_id.strip() == "":
        raise RuntimeError("The Airflow task context did not include a DagRun id.")
    return run_id


@dag(dag_id=GITHUB_ISSUES_DAG_ID, schedule=None, catchup=False)
def github_issues() -> None:
    """Create the raw and processed buckets, fetch issues, then aggregate them.

    ``schedule`` is unset so importing this module does not register a timetable.
    """

    @task(task_id=CREATE_BUCKETS_AIRFLOW_TASK_ID)
    async def create_buckets() -> None:
        """Create the raw and processed buckets when they are missing."""
        async with create_buckets_task_runner() as task_runner:
            await task_runner.run()

    @task(task_id=FETCH_AIRFLOW_TASK_ID)
    async def fetch_github_issues() -> StoredObject:
        """Fetch issues and upload the raw CSV."""
        async with create_fetch_task_runner(dag_run_id=_require_dag_run_id()) as task_runner:
            return await task_runner.run()

    @task(task_id=AGGREGATE_AIRFLOW_TASK_ID)
    async def aggregate_github_issues(raw_object: StoredObject) -> StoredObject:
        """Aggregate the raw CSV and upload the daily statistics.

        Args:
            raw_object: Bucket and key of the raw CSV.

        Returns:
            Bucket and key of the processed CSV.
        """
        async with create_aggregate_task_runner() as task_runner:
            return await task_runner.run(raw_object)

    # `>>` returns the downstream task, which is an unused expression under the type checker.
    ready = create_buckets()
    raw_object = fetch_github_issues()
    ready.set_downstream(raw_object)
    # The call site passes an XComArg. The task body receives the stored object.
    aggregate_github_issues(raw_object)  # pyright: ignore[reportArgumentType]


github_issues_dag = github_issues()
