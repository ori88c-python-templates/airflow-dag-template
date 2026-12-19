"""``stop`` closes only a connection this client opened."""

import duckdb
import pytest

from app.clients import DuckDbClient
from app.logger import LogManager


def test_stop_closes_the_connection_it_opened(log_manager: LogManager) -> None:
    """After ``stop``, another statement is refused."""
    client = DuckDbClient(log_manager.get_child_logger("DuckDbClient"))
    client.start()
    client.stop()

    with pytest.raises(RuntimeError, match="start"):
        client.execute("SELECT 1")


def test_injected_connection_is_not_closed(log_manager: LogManager) -> None:
    """``stop`` leaves a connection the caller supplied still usable."""
    connection = duckdb.connect(":memory:")
    client = DuckDbClient(
        log_manager.get_child_logger("DuckDbClient"),
        connection=connection,
    )
    client.start()
    client.stop()

    connection.execute("SELECT 1")
    connection.close()
