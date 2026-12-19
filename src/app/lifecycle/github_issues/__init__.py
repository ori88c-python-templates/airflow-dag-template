"""Task lifecycles for the GitHub-issues DAG."""

from app.lifecycle.github_issues.github_issues_aggregate_task_lifecycle import (
    create_aggregate_task_runner,
)
from app.lifecycle.github_issues.github_issues_create_buckets_task_lifecycle import (
    create_buckets_task_runner,
)
from app.lifecycle.github_issues.github_issues_fetch_task_lifecycle import (
    create_fetch_task_runner,
)

__all__ = [
    "create_aggregate_task_runner",
    "create_buckets_task_runner",
    "create_fetch_task_runner",
]
