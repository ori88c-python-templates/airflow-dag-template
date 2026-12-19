# unit

In-process tests only. Conventions are in [.cursor/rules/tests.mdc](../../.cursor/rules/tests.mdc).

## Table of Contents

- [Belongs here](#belongs-here)
- [Does not belong here](#does-not-belong-here)

## Belongs here

Layout mirrors `src/app/`: one directory per package, then one directory per component
under test, then one file per feature.

```
config/          airflow_task_settings, github user agent and token, github issues
                 repository URL and temp directory, object storage keys and
                 bucket names
clients/         github/github_client (start, stop, issue listing),
                 object_storage/s3_client, duckdb/duckdb_client
services/        github adapter, issue CSV writer, bucket ensurer, raw uploader,
                 issue workspace, daily stats, processed uploader, raw downloader
lifecycle/       lifecycle_manager (via the fetch factory), close_resource,
                 github_issues aggregate context, asyncio handler, SIGTERM
task_runner/     github_issues fetch, create-buckets, and aggregate runners
dags/            github_issues graph
logger/          log_manager, asyncio_exception_handler, sys_excepthook,
                 stdlib_log_handler, stdlib_log_bridge
distribution/    installed_app_version
```

Records written to a `sink` are read back with [`../log_records.py`](../log_records.py).
Configuration comes from [`../load_task_config.py`](../load_task_config.py). GitHub responses
come from [`../fake_github_search.py`](../fake_github_search.py).

## Does not belong here

A unit test never opens a socket, never talks to a real store, and never starts Docker.
