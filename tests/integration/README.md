# integration

A client or one task factory against MinIO. GitHub stays on the mock transport.
The whole DAG is not run here.

## Table of Contents

- [Belongs here](#belongs-here)
- [Does not belong here](#does-not-belong-here)
- [Running](#running)

## Belongs here

One [Testcontainers](https://testcontainers-python.readthedocs.io/) MinIO container per session,
started from [`../conftest.py`](../conftest.py) so e2e can share it. The image is Chainguard's
MinIO build, because `minio/minio` is no longer published. The fixture is skipped when the
Docker daemon is unreachable. Each test builds its own client and its own env file through
[`../load_task_config.py`](../load_task_config.py), with path-style addressing.

- `clients/object_storage/s3_client/test_roundtrip.py` creates a bucket, uploads bytes, and
  reads them back.
- `lifecycle/github_issues/github_issues_fetch_task_lifecycle/test_upload.py` runs the fetch
  factory and checks the raw object and the removed temp file.
- `lifecycle/github_issues/github_issues_aggregate_task_lifecycle/test_upload.py` seeds a raw
  object, runs the aggregate factory, and checks the processed object.

The root [`../conftest.py`](../conftest.py) marks every test collected under this tree as
`integration`.

## Does not belong here

Importing the DAG, calling `dag.test()`, or running the task image. Those are end to end.
In-process doubles belong in [`../unit/`](../unit/README.md).

## Running

```bash
uv run pytest -m integration
```
