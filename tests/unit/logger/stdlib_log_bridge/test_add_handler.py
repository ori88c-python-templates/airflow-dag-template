"""The additive handler joins the root without disturbing what is already there."""

import logging
from io import BytesIO

from app.logger import LogManager, add_stdlib_log_handler
from tests.log_records import read_records


def test_warning_is_structured_and_info_is_dropped_without_touching_the_root(
    log_manager: LogManager,
    sink: BytesIO,
) -> None:
    """An existing handler and the root level survive, and only warnings are bridged.

    Args:
        log_manager: Buffer-backed manager the added handler writes through.
        sink: Buffer that receives the bridged JSON.
    """
    root = logging.getLogger()
    previous_handlers = list(root.handlers)
    previous_level = root.level
    kept = logging.NullHandler()
    root.addHandler(kept)
    root.setLevel(logging.INFO)
    try:
        add_stdlib_log_handler(log_manager.get_child_logger("stdlib"))

        assert kept in root.handlers
        assert root.level == logging.INFO
        logging.getLogger("tests.sdk.client").warning("retrying after %s", "timeout")
        logging.getLogger("tests.sdk.client").info("sending request")
    finally:
        root.handlers = previous_handlers
        root.setLevel(previous_level)

    (record,) = read_records(sink)
    assert record["context"] == "stdlib"
    assert record["stdlib_logger"] == "tests.sdk.client"
    assert record["level"] == "warning"
    assert record["msg"] == "retrying after timeout"
