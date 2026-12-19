"""``start`` opens an in-memory database and proves it answers."""

from app.clients import DuckDbClient
from app.logger import LogManager


def test_start_opens_memory_and_answers_select_1(log_manager: LogManager) -> None:
    """A client with no injection can run a statement after ``start``."""
    client = DuckDbClient(log_manager.get_child_logger("DuckDbClient"))
    client.start()
    try:
        client.execute("SELECT 1")
    finally:
        client.stop()
