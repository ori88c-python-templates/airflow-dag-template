"""Process identity stamped on every log record of one task."""

import socket
from dataclasses import dataclass, field

from app.config import Environment
from app.distribution import installed_app_version


@dataclass(frozen=True, slots=True)
class ProcessIdentity:
    """Fields written on every record and protected from call-site kwargs.

    ``app_version`` and ``instance`` are filled when the caller omits them.
    A test passes either one to keep the record independent of the machine
    and of the installed distribution.

    Attributes:
        env: Deployment environment. The manager stamps ``env.value``.
        dag_id: Airflow DAG id.
        airflow_task: Airflow task id for this process.
        app_version: Installed distribution version. Defaults to
            ``installed_app_version()``.
        instance: Host name. Defaults to ``socket.gethostname()``.
    """

    env: Environment
    dag_id: str
    airflow_task: str
    app_version: str = field(default_factory=installed_app_version)
    instance: str = field(default_factory=socket.gethostname)
