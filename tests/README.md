# tests

The test suite, split by how much of the real world a test is allowed to touch.

## Table of Contents

- [Layout](#layout)
- [Running](#running)

## Layout

| Path | What belongs there |
| --- | --- |
| [`unit/`](unit/README.md) | In-process tests. Dependencies are injected (buffers, temp files, `AsyncMock`, `httpx2.MockTransport`). |
| [`integration/`](integration/README.md) | A client or one task factory against MinIO. Skipped when Docker is down. |
| [`e2e/`](e2e/README.md) | One `DAG.test()` happy path against live GitHub and MinIO. Skipped on Windows. |

Within each tree, layout mirrors `src/app/`: one directory per package, then one
directory per component under test, then one file per feature.

## Running

```bash
uv run pytest
uv run pytest -v
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest tests/e2e
```

`testpaths` in `pyproject.toml` lists `tests/unit`, then `tests/integration`, then `tests/e2e`, so a
bare `uv run pytest` collects in that order. Unit tests are offline. Integration runs when
Docker is up and skips when the daemon is down. E2e needs Docker, a network, and `fcntl`
(skipped on Windows; use the Dockerfile `e2e` target locally).

Conventions are defined in [.cursor/rules/tests.mdc](../.cursor/rules/tests.mdc).
