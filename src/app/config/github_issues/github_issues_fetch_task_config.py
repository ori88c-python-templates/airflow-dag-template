"""Configuration for the fetch task of the GitHub-issues DAG."""

from typing import ClassVar

from pydantic import Field

from app.config.airflow_task_settings import AirflowTaskSettings
from app.config.github_issues_config import GithubIssuesConfig
from app.config.object_storage_config import ObjectStorageConfig


class FetchTaskConfig(AirflowTaskSettings):
    """Settings the fetch task reads from the environment.

    Attributes:
        ENV: The deployment environment. Inherited from :class:`AirflowTaskSettings`.
        logger: Structured logging settings. Inherited from :class:`AirflowTaskSettings`.
        object_storage: Credentials and the raw bucket the CSV is uploaded to.
        github_issues: Which repository to read, and how many issues to keep.
    """

    owned_env_prefixes: ClassVar[tuple[str, ...]] = (
        "LOGGER__",
        "OBJECT_STORAGE__",
        "GITHUB_ISSUES__",
    )

    object_storage: ObjectStorageConfig
    github_issues: GithubIssuesConfig = Field(default_factory=GithubIssuesConfig)
