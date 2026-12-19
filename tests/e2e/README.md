# e2e

One happy-path `DAG.test()` of the demo DAG against live GitHub and the session MinIO.

## Table of Contents

- [Belongs here](#belongs-here)
- [Does not belong here](#does-not-belong-here)
- [Running](#running)

## Belongs here

The [happy-path test](dags/github_issues_dag/test_happy_path.py) explicitly runs the DAG
and checks for a successful DagRun and two CSVs at the expected MinIO keys, each with
its expected header and at least one data row. Retries, empty listings, and bucket errors
stay in unit and integration.

[Function-scoped fixtures](dags/github_issues_dag/conftest.py) prepare a temporary
Airflow home and SQLite DB location, reserve fresh bucket names for the DAG to create,
and own the S3 reader. The test runs `DAG.test(use_executor=False)` in a child Python
process, where the tasks and XCom run through Airflow without changing pytest's
environment, working directory, or logging. The child ignores the developer's `.env`
and pins 180 issues from `pallets/flask`, and it forwards `GITHUB_ISSUES__TOKEN`
when one is set.
The result, log, and both downloaded reports are separate files in the test's temporary directory.

The root [`../conftest.py`](../conftest.py) marks every test collected under this tree as
`e2e` and owns the session MinIO fixture shared with integration.

## Does not belong here

A client or one task factory against MinIO belongs in
[`../integration/`](../integration/README.md). In-process tests (buffers, temp files,
`AsyncMock`) belong in [`../unit/`](../unit/README.md).

## Running

The `Test / e2e` entry in the [CI matrix](../../.github/workflows/ci.yml) runs only this
directory and passes the Actions token to pytest. Native Windows skips the module because
Airflow's database models require `fcntl`.

Follow [Run the demo DAG once](../../README.md#run-the-demo-dag-once) for the Linux and
PowerShell/Docker instructions, including how to keep the reports and log after MinIO stops.
