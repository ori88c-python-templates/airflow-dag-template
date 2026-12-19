"""Process identity fields stamped on every LogManager record."""

import socket
from dataclasses import replace
from io import BytesIO

from app.config import Environment, LoggerConfig, LogLevel
from app.distribution import installed_app_version
from app.logger.log_manager import LogManager
from app.logger.process_identity import ProcessIdentity
from tests.log_records import read_records


def test_omitted_defaults_stamp_the_host_and_installed_version(
    sink: BytesIO, process_identity: ProcessIdentity
) -> None:
    """Leaving instance and app_version unset fills both from their factories."""
    log = LogManager(
        LoggerConfig(MIN_LOG_LEVEL=LogLevel.DEBUG),
        ProcessIdentity(
            env=Environment.STAGING,
            dag_id=process_identity.dag_id,
            airflow_task=process_identity.airflow_task,
        ),
        stream=sink,
    ).get_child_logger("UsersService")

    log.info("user.created")

    (record,) = read_records(sink)
    assert record["env"] == Environment.STAGING.value
    assert record["dag_id"] == process_identity.dag_id
    assert record["airflow_task"] == process_identity.airflow_task
    assert record["instance"] == socket.gethostname()
    assert record["app.version"] == installed_app_version()
    assert "app" not in record


def test_explicit_instance_and_version_are_stamped(
    sink: BytesIO, process_identity: ProcessIdentity
) -> None:
    """A caller-supplied host and version replace both defaults."""
    log = LogManager(
        LoggerConfig(MIN_LOG_LEVEL=LogLevel.DEBUG),
        replace(process_identity, app_version="9.9.9", instance="worker-1"),
        stream=sink,
    ).get_child_logger("UsersService")

    log.info("user.created")

    (record,) = read_records(sink)
    assert record["instance"] == "worker-1"
    assert record["app.version"] == "9.9.9"


def test_two_managers_do_not_share_env(sink: BytesIO, process_identity: ProcessIdentity) -> None:
    """A second manager's env does not leak into the first manager's records."""
    other_sink = BytesIO()
    first = LogManager(
        LoggerConfig(MIN_LOG_LEVEL=LogLevel.DEBUG),
        process_identity,
        stream=sink,
    )
    second = LogManager(
        LoggerConfig(MIN_LOG_LEVEL=LogLevel.DEBUG),
        replace(process_identity, env=Environment.PROD, airflow_task="other"),
        stream=other_sink,
    )

    first.get_child_logger("First").info("first.event")
    second.get_child_logger("Second").info("second.event")

    (first_record,) = read_records(sink)
    (second_record,) = read_records(other_sink)
    assert first_record["env"] == Environment.DEV.value
    assert second_record["env"] == Environment.PROD.value
    assert first_record["airflow_task"] == process_identity.airflow_task
    assert second_record["airflow_task"] == "other"
