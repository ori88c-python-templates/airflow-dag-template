"""Function-scoped resources for the GitHub-issues DAG test."""

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Final
from uuid import uuid4

import pytest
from pydantic import HttpUrl, SecretStr

from app.clients import S3Client
from app.config import ObjectStorageConfig
from app.logger import LogManager
from tests.e2e.dags.github_issues_dag.dag_test_process import DagTestWorkspace
from tests.integration.helpers import MinioStore

_OVERRIDE_NAMES: Final = frozenset(
    {
        "ENV",
        "DAG_RUN_ID",
        "GITHUB_ISSUES",
        "LOGGER",
        "OBJECT_STORAGE",
        "PYTHON_OPERATORS_VIRTUAL_ENV_MODE",
    }
)
_OVERRIDE_PREFIXES: Final = (
    "AIRFLOW_",
    "_AIRFLOW_",
    "GITHUB_ISSUES__",
    "LOGGER__",
    "OBJECT_STORAGE__",
)
_DAG_SHIM: Final = """\
from airflow.sdk import DAG as DAG

from app.dags.github_issues_dag import github_issues_dag as github_issues_dag
"""
_PINNED_REPO_URL: Final = "https://github.com/pallets/flask"
_PINNED_MAX_ISSUES: Final = "180"


@pytest.fixture
def e2e_storage(minio_store: MinioStore) -> ObjectStorageConfig:
    """Reserve unique names on session MinIO; the DAG creates both buckets."""
    suffix = uuid4().hex
    return ObjectStorageConfig(
        ENDPOINT_URL=HttpUrl(minio_store.endpoint),
        ACCESS_KEY_ID=SecretStr(minio_store.access_key),
        SECRET_ACCESS_KEY=SecretStr(minio_store.secret_key),
        USE_PATH_STYLE=True,
        RAW_BUCKET=f"e2e-raw-{suffix}",
        PROCESSED_BUCKET=f"e2e-processed-{suffix}",
    )


@pytest.fixture
def s3_reader(e2e_storage: ObjectStorageConfig, log_manager: LogManager) -> Iterator[S3Client]:
    """Yield a started MinIO client for reading the DAG's output."""
    client = S3Client(e2e_storage, log_manager.get_child_logger("S3Client"))
    try:
        client.start()
        yield client
    finally:
        client.stop()


@pytest.fixture
def airflow_workspace(tmp_path: Path, e2e_storage: ObjectStorageConfig) -> DagTestWorkspace:
    """Prepare a fresh Airflow home and pass settings only to the child process."""
    airflow_home = tmp_path / "airflow"
    dags_dir = airflow_home / "dags"
    dags_dir.mkdir(parents=True)
    # DAG.test serializes the DAG through the local bundle before creating its run.
    # The explicit Airflow import lets safe-mode discovery find the shim.
    (dags_dir / "github_issues_dag.py").write_text(_DAG_SHIM, encoding="utf-8")

    return DagTestWorkspace(
        working_dir=tmp_path,
        environment=_child_environment(airflow_home, dags_dir, e2e_storage),
    )


def _child_environment(
    airflow_home: Path, dags_dir: Path, storage: ObjectStorageConfig
) -> dict[str, str]:
    """Preserve OS and network settings but replace inherited workflow configuration."""
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() not in _OVERRIDE_NAMES and not key.upper().startswith(_OVERRIDE_PREFIXES)
    }
    db_path = airflow_home / "airflow.db"
    env.update(
        {
            "AIRFLOW_HOME": str(airflow_home),
            "AIRFLOW__CORE__DAGS_FOLDER": str(dags_dir),
            "AIRFLOW__CORE__LOAD_EXAMPLES": "false",
            "AIRFLOW__DATABASE__SQL_ALCHEMY_CONN": f"sqlite:///{db_path.as_posix()}",
            # Airflow's synchronous shutdown cannot close pooled aiosqlite connections.
            "AIRFLOW__DATABASE__SQL_ALCHEMY_POOL_ENABLED": "false",
            "OBJECT_STORAGE__ENDPOINT_URL": str(storage.ENDPOINT_URL),
            "OBJECT_STORAGE__ACCESS_KEY_ID": storage.ACCESS_KEY_ID.get_secret_value(),
            "OBJECT_STORAGE__SECRET_ACCESS_KEY": storage.SECRET_ACCESS_KEY.get_secret_value(),
            "OBJECT_STORAGE__REGION": storage.REGION,
            "OBJECT_STORAGE__USE_PATH_STYLE": str(storage.USE_PATH_STYLE).lower(),
            "OBJECT_STORAGE__RAW_BUCKET": storage.RAW_BUCKET,
            "OBJECT_STORAGE__PROCESSED_BUCKET": storage.PROCESSED_BUCKET,
            "GITHUB_ISSUES__REPO_URL": _PINNED_REPO_URL,
            "GITHUB_ISSUES__MAX_ISSUES": _PINNED_MAX_ISSUES,
            "GITHUB_ISSUES__TEMP_DIR": str(airflow_home.parent / "work"),
        }
    )
    # CI supplies this. Every other inherited GitHub setting stays dropped.
    token = _inherited_token()
    if token is not None:
        env["GITHUB_ISSUES__TOKEN"] = token
    return env


def _inherited_token() -> str | None:
    """Return the parent process token, when one is set.

    Returns:
        The token value, or ``None`` when the run should stay unauthenticated.
    """
    for key, value in os.environ.items():
        if key.upper() == "GITHUB_ISSUES__TOKEN" and value:
            return value
    return None
