"""A blank DagRun id fails before the fetch factory builds configuration."""

import pytest

from app.lifecycle.github_issues import create_fetch_task_runner


async def test_a_blank_dag_run_id_fails_before_a_client_starts() -> None:
    """Whitespace is not a DagRun id, and no client is opened to discover that."""
    with pytest.raises(ValueError, match="dag_run_id is required"):
        async with create_fetch_task_runner(dag_run_id="   "):
            pass
