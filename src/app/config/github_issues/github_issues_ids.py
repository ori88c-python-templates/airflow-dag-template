"""Stable ids for the GitHub-issues DAG and its tasks.

The DAG module and each task factory import these. The log line stamps the same
strings the Airflow task id and dag id use.
"""

from typing import Final

GITHUB_ISSUES_DAG_ID: Final = "github_issues"
CREATE_BUCKETS_AIRFLOW_TASK_ID: Final = "create_buckets"
FETCH_AIRFLOW_TASK_ID: Final = "fetcher"
AGGREGATE_AIRFLOW_TASK_ID: Final = "aggregator"
