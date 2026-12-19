"""Launch the isolated Airflow test and read its result without importing Airflow."""

import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from pydantic import BaseModel, Field, ValidationError

_RUN_TIMEOUT_SECONDS: Final = 120


@dataclass(frozen=True, slots=True)
class DagTestWorkspace:
    """Scratch directory and child-only environment prepared by the fixture."""

    working_dir: Path
    environment: Mapping[str, str] = field(repr=False)

    @property
    def log_path(self) -> Path:
        """Return the path to the process's combined output."""
        return self.working_dir / "dag_test.log"

    def read_log(self) -> str:
        """Read the combined output for test failure diagnostics."""
        return self.log_path.read_text(encoding="utf-8", errors="replace")


class DagTestResult(BaseModel):
    """Airflow run identity and state, written separately from the child logs."""

    run_id: str = Field(min_length=1)
    state: str = Field(min_length=1)


def run_dag_test(workspace: DagTestWorkspace) -> DagTestResult:
    """Run the DAG in a fresh interpreter and parse the result.

    Args:
        workspace: Temporary working directory and configuration for this run.

    Returns:
        Airflow's run ID and state, including failure states.

    Raises:
        AssertionError: The process timed out, failed, or produced no valid result.
    """
    result_path = workspace.working_dir / "dag_run.json"
    result_path.unlink(missing_ok=True)
    script = Path(__file__).with_name("run_dag.py").resolve()
    try:
        with workspace.log_path.open("wb") as log:
            subprocess.run(
                [sys.executable, "-I", "-u", str(script), str(result_path)],
                cwd=workspace.working_dir,
                env=workspace.environment,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=_RUN_TIMEOUT_SECONDS,
            )
    except subprocess.TimeoutExpired as exc:
        raise AssertionError(
            f"DAG.test() timed out after {_RUN_TIMEOUT_SECONDS}s:\n{workspace.read_log()}"
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise AssertionError(
            f"DAG.test() child exited with code {exc.returncode}:\n{workspace.read_log()}"
        ) from exc

    try:
        return DagTestResult.model_validate_json(result_path.read_bytes(), strict=True)
    except (OSError, ValidationError) as exc:
        raise AssertionError(
            f"DAG.test() child did not write a valid result at {result_path}:\n"
            f"{workspace.read_log()}"
        ) from exc
