"""Configuration for the create-buckets task of the GitHub-issues DAG."""

from typing import ClassVar

from app.config.airflow_task_settings import AirflowTaskSettings
from app.config.object_storage_config import ObjectStorageConfig


class CreateBucketsTaskConfig(AirflowTaskSettings):
    """Settings the create-buckets task reads from the environment.

    Attributes:
        ENV: The deployment environment. Inherited from :class:`AirflowTaskSettings`.
        logger: Structured logging settings. Inherited from :class:`AirflowTaskSettings`.
        object_storage: Credentials and the raw and processed bucket names.
    """

    owned_env_prefixes: ClassVar[tuple[str, ...]] = ("LOGGER__", "OBJECT_STORAGE__")

    object_storage: ObjectStorageConfig
