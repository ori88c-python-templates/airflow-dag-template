"""Immutable identity constants that must not be overridden by the environment.

The log ``app`` identity used to be a single process-wide name. A task stamps
``dag_id`` and ``airflow_task`` instead. ``PACKAGE_NAME`` is the distribution
identity used as the default GitHub user agent. It is not a deployment setting
and it is not a log field: putting the package name in ``.env`` is unnecessary,
and a task must not be renamed by an environment variable.
"""

from typing import Final

PACKAGE_NAME: Final = "airflow-dag-template"
