"""Configuration for the aggregate task of the GitHub-issues DAG."""

from typing import ClassVar

from pydantic import Field

from app.config.airflow_task_settings import AirflowTaskSettings
from app.config.github_issues_config import GithubIssuesConfig
from app.config.object_storage_config import ObjectStorageConfig


class AggregateTaskConfig(AirflowTaskSettings):
    """Settings the aggregate task reads from the environment.

    The object store and the temp directory are the same settings the fetch task
    uses. This task downloads from ``RAW_BUCKET`` and uploads to ``PROCESSED_BUCKET``.
    It does not read the Airflow run id; that id is already in the raw object key.

    Attributes:
        ENV: The deployment environment. Inherited from :class:`AirflowTaskSettings`.
        logger: Structured logging settings. Inherited from :class:`AirflowTaskSettings`.
        object_storage: Credentials and both bucket names.
        github_issues: Supplies ``TEMP_PATH``. The repository settings are unused here.
    """

    owned_env_prefixes: ClassVar[tuple[str, ...]] = (
        "LOGGER__",
        "OBJECT_STORAGE__",
        "GITHUB_ISSUES__",
    )

    object_storage: ObjectStorageConfig
    github_issues: GithubIssuesConfig = Field(default_factory=GithubIssuesConfig)
