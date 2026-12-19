"""Configuration for the GitHub-issues DAG, one model per task."""

from app.config.github_issues.github_issues_aggregate_task_config import AggregateTaskConfig
from app.config.github_issues.github_issues_create_buckets_task_config import (
    CreateBucketsTaskConfig,
)
from app.config.github_issues.github_issues_fetch_task_config import FetchTaskConfig
from app.config.github_issues.github_issues_ids import (
    AGGREGATE_AIRFLOW_TASK_ID,
    CREATE_BUCKETS_AIRFLOW_TASK_ID,
    FETCH_AIRFLOW_TASK_ID,
    GITHUB_ISSUES_DAG_ID,
)

__all__ = [
    "AGGREGATE_AIRFLOW_TASK_ID",
    "CREATE_BUCKETS_AIRFLOW_TASK_ID",
    "FETCH_AIRFLOW_TASK_ID",
    "GITHUB_ISSUES_DAG_ID",
    "AggregateTaskConfig",
    "CreateBucketsTaskConfig",
    "FetchTaskConfig",
]
