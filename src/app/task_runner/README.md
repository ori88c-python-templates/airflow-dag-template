# task_runner

One orchestrator per task. `run()` is what the DAG task awaits after the factory has started
that task's resources.

## Table of Contents

- [Belongs here](#belongs-here)
- [Does not belong here](#does-not-belong-here)
- [Why a layer of its own](#why-a-layer-of-its-own)

## Belongs here

- `<dag_name>/<dag_name>_<task>_task_runner.py`. The constructor takes that task's services
  dataclass and a child logger. Callers import `from app.task_runner.<dag_name> import
  FetchTaskRunner`. The top-level package re-exports nothing.
- The order of that task's workflow: which of its services runs first, which result feeds the
  next step, and which steps run concurrently.

The create-buckets runner ensures the raw bucket, then the processed bucket. The fetch runner
clears the temp directory, fetches issues, writes the CSV, uploads it, and returns the bucket
and key. The aggregate runner clears that directory, downloads the raw object, writes the
daily statistics, uploads them, and returns the processed bucket and key. The GitHub-issues
flows, one diagram per task, are in
[github_issues/README.md](github_issues/README.md). The DAG runs those tasks one after another.

## Does not belong here

- The work of a step. Data transformation, validation, retries, loops over records, and I/O
  belong in a service, where they are unit-tested on their own. If `run()` grows branches, a
  service is missing.
- Clients. The runner receives its own services only, so it cannot reach past a service to a
  client, and it cannot see another task's services.
- Constructing anything. The task's lifecycle module builds the services and this runner.

## Why a layer of its own

The runner takes a services type that lives in [`state/`](../state/README.md), so it has to sit
above that package and cannot live in `services/`. Sitting directly below `lifecycle/` also makes
the split structural: `uv run lint-imports` fails if a service imports the runner, so services
stay independent steps the orchestrator composes.
