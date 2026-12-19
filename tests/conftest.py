"""Fixtures and collection hooks shared by unit, integration, and e2e tests.

``sink`` and ``log_manager`` are always available. Tests under ``integration/`` and
``e2e/`` are marked with their tree's name, so ``-m`` can select or skip them.

The session MinIO fixture is here so integration and e2e share one container. Unit
tests do not request it, so they do not start MinIO.
"""

from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Final, cast

import docker
import pytest
from testcontainers.community.minio import MinioContainer

from app.config import Environment, LoggerConfig
from app.logger import LogManager, ProcessIdentity
from tests.integration.helpers import MinioStore

_TESTS_ROOT: Final = Path(__file__).resolve().parent
_MARKED_TREES: Final = frozenset({"integration", "e2e"})

# The testcontainers default is minio/minio, which Docker Hub and Quay no longer
# publish. Chainguard still ships a MinIO-compatible server.
_MINIO_IMAGE: Final = (
    "cgr.dev/chainguard/minio:latest"
    "@sha256:33c0bd052ced5ed23feb802e08c43dc241129ceeccec4182be87fdfb7cccfcf7"
)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark every test under ``integration/`` or ``e2e/`` with that tree's name.

    Args:
        items: The collected session. Tests outside those trees are left unmarked.
    """
    for item in items:
        if not item.path.is_relative_to(_TESTS_ROOT):
            continue
        tree = item.path.relative_to(_TESTS_ROOT).parts[0]
        if tree in _MARKED_TREES:
            item.add_marker(tree)


def _docker_is_available() -> bool:
    """Return whether a Docker daemon answers.

    Returns:
        True when the daemon accepts a ping.
    """
    try:
        docker.from_env().ping()  # pyright: ignore[reportUnknownMemberType]
    except Exception:
        return False
    return True


@pytest.fixture(scope="session")
def minio_store() -> Iterator[MinioStore]:
    """Start MinIO once and publish its endpoint and credentials.

    Yields:
        The endpoint, keys, and the two bucket names. The buckets are not created
        here; each test creates the ones it writes to.

    Skips:
        The session when the Docker daemon is unreachable.
    """
    if not _docker_is_available():
        pytest.skip("Docker is not available")

    container = MinioContainer(image=_MINIO_IMAGE)
    container.with_env("MINIO_ROOT_USER", container.access_key)
    container.with_env("MINIO_ROOT_PASSWORD", container.secret_key)
    container.start()
    try:
        config = cast(dict[str, str], container.get_config())  # pyright: ignore[reportUnknownMemberType]
        endpoint = config["endpoint"]
        if "://" not in endpoint:
            endpoint = f"http://{endpoint}"
        yield MinioStore(
            endpoint=endpoint,
            access_key=config["access_key"],
            secret_key=config["secret_key"],
            raw_bucket="github-raw",
            processed_bucket="github-processed",
        )
    finally:
        container.stop()


@pytest.fixture
def sink() -> BytesIO:
    """Provide an in-memory binary stream standing in for stdout.

    Returns:
        An empty buffer that a :class:`LogManager` can write records to.
    """
    return BytesIO()


@pytest.fixture
def process_identity() -> ProcessIdentity:
    """Provide a stable identity that does not name the demo DAG.

    Returns:
        Identity with a fixed version, so records do not follow the installed package.
    """
    return ProcessIdentity(
        env=Environment.DEV,
        dag_id="dag",
        airflow_task="task",
        app_version="0.1.0",
    )


@pytest.fixture
def log_manager(sink: BytesIO, process_identity: ProcessIdentity) -> LogManager:
    """Provide a LogManager that writes to ``sink``.

    Args:
        sink: Buffer every record is written to. Tests that inspect logs request
            this fixture; tests that do not can ignore it.
        process_identity: Identity stamped on every record this manager writes.

    Returns:
        A manager whose records tests can ignore or inspect without touching stdout.
    """
    return LogManager(LoggerConfig(), process_identity, stream=sink)
