"""The GitHub-issues DAG graph, without running any task."""

import structlog


def test_tasks_run_create_buckets_then_fetcher_then_aggregator() -> None:
    """Task ids and edges are the graph. Nothing is executed."""
    try:
        from airflow.sdk import DAG  # noqa: PLC0415

        from app.dags.github_issues_dag import github_issues_dag  # noqa: PLC0415

        assert isinstance(github_issues_dag, DAG)
        assert set(github_issues_dag.task_dict) == {"create_buckets", "fetcher", "aggregator"}
        fetcher = github_issues_dag.get_task("fetcher")
        aggregator = github_issues_dag.get_task("aggregator")
        assert fetcher.upstream_task_ids == {"create_buckets"}
        assert aggregator.upstream_task_ids == {"fetcher"}
        assert github_issues_dag.schedule is None
    finally:
        structlog.reset_defaults()
