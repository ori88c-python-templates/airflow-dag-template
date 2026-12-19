"""Composition root: builds each task's state and owns startup and shutdown.

Per-DAG factories are not re-exported here. Import them from
``app.lifecycle.<dag_name>``.
"""

from app.lifecycle.close_resource import close_resource
from app.lifecycle.lifecycle_manager import LifecycleManager

__all__ = [
    "LifecycleManager",
    "close_resource",
]
