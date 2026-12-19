"""Child entry point for running the demo DAG in a fresh Airflow process."""

import json
import sys
from pathlib import Path


def _run_dag(result_path: Path) -> None:
    """Initialize the child's metadata DB, run the DAG, and record its outcome."""
    from airflow.utils.db import initdb  # noqa: PLC0415

    from app.dags.github_issues_dag import github_issues_dag  # noqa: PLC0415

    initdb()
    dag_run = github_issues_dag.test(use_executor=False)  # pyright: ignore[reportUnknownMemberType]
    result_path.write_text(
        json.dumps({"run_id": dag_run.run_id, "state": dag_run.state}),
        encoding="utf-8",
    )


if __name__ == "__main__":
    _run_dag(Path(sys.argv[1]))
