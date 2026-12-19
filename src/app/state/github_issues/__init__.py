"""State for the GitHub-issues DAG, one module per task."""

from app.state.github_issues.github_issues_aggregate_task_state import (
    AggregateTaskClients,
    AggregateTaskServices,
    AggregateTaskState,
)
from app.state.github_issues.github_issues_create_buckets_task_state import (
    CreateBucketsTaskClients,
    CreateBucketsTaskServices,
    CreateBucketsTaskState,
)
from app.state.github_issues.github_issues_fetch_task_state import (
    FetchTaskClients,
    FetchTaskServices,
    FetchTaskState,
)

__all__ = [
    "AggregateTaskClients",
    "AggregateTaskServices",
    "AggregateTaskState",
    "CreateBucketsTaskClients",
    "CreateBucketsTaskServices",
    "CreateBucketsTaskState",
    "FetchTaskClients",
    "FetchTaskServices",
    "FetchTaskState",
]
