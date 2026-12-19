"""``execute`` refuses to run before ``start``."""

import pytest

from app.clients import DuckDbClient
from app.logger import LogManager


def test_execute_before_start_raises(log_manager: LogManager) -> None:
    """A statement cannot run before ``start``."""
    client = DuckDbClient(log_manager.get_child_logger("DuckDbClient"))

    with pytest.raises(RuntimeError, match="start"):
        client.execute("SELECT 1")
