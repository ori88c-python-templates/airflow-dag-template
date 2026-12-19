"""In-memory DuckDB connection with explicit lifecycle hooks."""

from collections.abc import Sequence
from typing import Final

import duckdb
from structlog.typing import FilteringBoundLogger

_PROBE: Final = "SELECT 1"


class DuckDbClient:
    """Owns one in-memory DuckDB connection for the run.

    Construction does not open a connection. ``start`` does, which is why it runs in
    the composition root's init rather than in ``__init__``. DuckDB is in-process, so
    there is no socket and no database file. The calls are synchronous and block the
    caller until they return. The SQL is supplied by a service; this client does not
    know the aggregation.
    """

    def __init__(
        self,
        logger: FilteringBoundLogger,
        *,
        connection: duckdb.DuckDBPyConnection | None = None,
    ) -> None:
        """Store the logger and an optional connection. Does not connect.

        Args:
            logger: Child logger named after this class.
            connection: Pre-built connection. Production leaves this unset. Tests pass
                one so ``stop`` does not close a connection the test still holds.
        """
        self._logger: Final = logger
        self._connection: duckdb.DuckDBPyConnection | None = connection
        self._opened = False
        self._started = False

    def start(self) -> None:
        """Open an in-memory connection and prove it answers.

        An injected connection is kept as it is and is not probed. A failure leaves
        the connection closable by ``stop``.
        """
        self._logger.info("duckdb.starting")
        if self._connection is None:
            self._connection = duckdb.connect(":memory:")
            self._opened = True
            self._connection.execute(_PROBE)
        self._started = True
        self._logger.info("duckdb.started")

    def stop(self) -> None:
        """Close a connection this client opened.

        An injected connection is left open. Safe to call if ``start`` never ran or
        failed: nothing is closed until this client opened a connection, and a second
        call closes nothing.
        """
        self._logger.info("duckdb.stopping")
        if self._opened and self._connection is not None:
            self._connection.close()
            self._connection = None
            self._opened = False
        self._started = False
        self._logger.info("duckdb.stopped")

    def execute(self, sql: str, parameters: Sequence[object] = ()) -> None:
        """Run ``sql`` with ``parameters`` bound in order.

        Args:
            sql: Statement the caller owns. Placeholders are ``?``.
            parameters: Values for those placeholders.

        Raises:
            RuntimeError: If ``start`` has not completed.
        """
        self._require_connection().execute(sql, list(parameters))

    def _require_connection(self) -> duckdb.DuckDBPyConnection:
        """Return the started connection.

        Returns:
            The connection opened or injected during ``start``.

        Raises:
            RuntimeError: If a statement runs before ``start``.
        """
        if not self._started or self._connection is None:
            raise RuntimeError("DuckDbClient.start() must run before a statement.")
        return self._connection
