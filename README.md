# Airflow DAG Template

[![CI](https://github.com/ori88c-python-templates/airflow-dag-template/actions/workflows/ci.yml/badge.svg)](https://github.com/ori88c-python-templates/airflow-dag-template/actions/workflows/ci.yml)
[![Audit](https://github.com/ori88c-python-templates/airflow-dag-template/actions/workflows/audit.yml/badge.svg)](https://github.com/ori88c-python-templates/airflow-dag-template/actions/workflows/audit.yml)

A production-grade foundation for Airflow DAGs: architecture, production logging, and configuration out of the box, so you can **focus on the product** from the start.

An Airflow task has the attributes of a standalone application: its own configuration, async resources, lifecycle management, and business logic. DAG files rarely treat it as one. Tasks tend to need the same resources in slightly different combinations, so setup and cleanup code is duplicated **even within a single DAG**, and more so in a repository that holds many.

This template keeps the DAG definition an orchestrator. It declares the tasks and the edges between them; lifecycle management and each task's dependencies are abstracted away, so the DAG reads as **a declarative contract rather than a block of code**. Each task delegates its work to its own runner, the orchestrator component for that task.

Like the [Task Runner](https://github.com/ori88c-python-templates/task-runner-template), [FastAPI](https://github.com/ori88c-python-templates/fastapi-polyrepo-template), and [FastMCP](https://github.com/ori88c-python-templates/fastmcp-polyrepo-template) templates, it demonstrates dependency injection, zero global state, and a single composition root. Unlike them, the composition root is per Airflow task: **each task has its own triplet of config, state, and `LifecycleManager`**.

## Table of Contents

- [Highlights](#highlights)
- [Why this template](#why-this-template)
- [Architecture](#architecture)
- [Demo DAG: GitHub issues](#demo-dag-github-issues)
- [Layout](#layout)
- [Add a DAG or task](#add-a-dag-or-task)
- [Lifecycle](#lifecycle)
- [Airflow Task Configuration](#airflow-task-configuration)
- [Structured JSON logging](#structured-json-logging)
- [Running locally](#running-locally)
- [Container image](#container-image)
- [Production deploy](#production-deploy)
- [Testing](#testing)
- [Linting and type checking](#linting-and-type-checking)
- [Pre-commit hooks](#pre-commit-hooks)
- [CI](#ci)

## Highlights

- **Dependency injection, zero global state** 🧩: Every component takes dependencies in `__init__`. Each Airflow task has its own composition root: its factory, `create_<task>_task_runner`, builds that task's config and a `LifecycleManager`, which constructs the clients, services, loggers, and the task's runner and wires them. The deliberate lack of module-level config, loggers, and clients lets a DAG file be parsed without opening a connection, and lets tests inject dependencies instead of monkeypatching or process-wide setup.
- **A config, state, and lifecycle per Airflow task** 🧱: Tasks reuse the same client and service classes, and each task declares only the combination it needs. No task imports another task's config, state, or lifecycle, and no open connection is shared between tasks. Adding a task adds its own modules and one entry in the DAG; it does not edit another task's modules.
- **One async context per Airflow task** 🔁: `async with create_<task>_task_runner() as task_runner:` starts every client in dependency order, yields the runner, and tears everything down in reverse order, however the block ends: success, an exception, a failed startup, or SIGTERM. A Kubernetes eviction or `docker stop` cancels the task and closes its clients instead of killing the process mid-run.
- **Slim DAG, thin orchestrator, testable steps** 🧭: The DAG decides which tasks run and in which order. A task's runner decides which services run and in which order; services do the work and clients do the I/O. Packages import downward only: `lint-imports` fails upward imports, any Airflow import outside `dags/`, and imports between sibling tasks, so you can test each step without the layers above it and without Airflow.
- **Nested Pydantic config** ⚙️: Each Airflow task's config composes only the resource-specific models that task owns. Invalid config — including an unknown key under a prefix the task owns — fails when the task starts, before a single client is constructed.
- **Structured JSON logging** 📡: Every line carries prod-grade fields (`dag_id`, `airflow_task`, `env`, `instance`, `app.version`). Each component gets a named child logger with its own `context`; third-party SDK warnings from stdlib `logging` are bridged into the same JSON stream, without removing the handlers Airflow installed.
- **Tests from day 1** 🧪: In-process unit tests cover config, logging, clients, services, runners, the DAG graph, and the lifecycle including the SIGTERM path. Integration tests run against a real S3-compatible store in Testcontainers, and an e2e test executes a complete DagRun. **The CI matrix reports `Test / unit`, `Test / integration`, and `Test / e2e` as separate checks**, each with its own result and duration.
- **A fully working demo DAG** 🚀: The included [demo DAG](#demo-dag-github-issues) fetches issue statistics from GitHub, aggregates them via DuckDB, and uploads the aggregated CSV to an S3 bucket. Replace it with your own DAG, or keep it as a reference while you add one.
- **Cursor rules that keep the conventions** 🤖: [`AGENTS.md`](AGENTS.md) is the index an agent reads first. [`.cursor/rules`](.cursor/rules) holds the rules, so AI-assisted edits copy this architecture instead of inventing a new one.
- **Production-shaped ops** 🚢: Non-root multi-stage image whose default command is Airflow's `execute_workload`, and GitHub Actions CI.
- **Supply-chain hygiene** 🔒: SHA-pinned Actions, weekly Dependabot for the `uv` lockfile and GitHub Actions, and a separate `uv audit` workflow on push and pull request. A weekly schedule runs that audit too, so a CVE published while `main` is idle still fails the Audit badge.

## Why this template

Airflow prescribes how tasks are scheduled, retried, and connected to each other. It does not prescribe an architecture for the code inside a task. Without widely shared project conventions, **tightly coupled components, module-level globals, and related anti-patterns are common in DAG repositories**, in part because tutorials and SDK docs favor short examples that build a client at import time for brevity.

In Airflow that shortcut has a cost of its own. The DAG processor [executes a DAG file's top-level code repeatedly](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html#top-level-python-code), not once per run, so a client built at import time is built again on every parse, before any task has started. Here, parsing a DAG file declares tasks and edges; it constructs no client and opens no connection.

The risk is sharper in AI-assisted development: each existing pattern becomes the baseline the next change copies. This template is a **starting architecture that follows best practices from the first commit**, so you can spend the remaining effort on the pipelines themselves.

The guiding constraint: nothing important is reachable through a module-level global. No global config object, no global logger, no import-time singletons. Every component declares what it needs in its `__init__`, and a **single composition root per task** wires those dependencies together. That is what makes the code testable without monkeypatching and without import-order surprises.

## Architecture

Each Airflow task is a layered stack below its own composition root. Imports point downward only.

```text
                         dags/                 declares tasks and edges; each task awaits its runner
                            |
                       lifecycle/              one composition root per task: builds, starts, tears down
                            |
   . . . . . . . . . . . . .|. . . . . . . . . . . . . . . . . . . .
                            v
   Orchestration       task_runner/            one runner per task: which services run, in which order
   . . . . . . . . . . . . .|. . . . . . . . . . . . . . . . . . . .
                            v
                       state/                  typed per-task state; the runner gets its services only
   . . . . . . . . . . . . .|. . . . . . . . . . . . . . . . . . . .
                            v
   Service layer       services/               business logic
   . . . . . . . . . . . . .|. . . . . . . . . . . . . . . . . . . .
                            v
   Data access layer   clients/                databases, object storage, external APIs, SDKs

   Imports point downward only. A client never imports a service, and never
   reads a task's state.

   Cross-cutting, importable from any layer, importing none of them:
       models/     logger/     distribution/     config/
```

A DAG module declares tasks and edges and calls one factory per task. It does not construct a config, a client, or a `LifecycleManager`. A runner calls a service; a service calls a client. A runner receives its own task's services only, so it cannot reach a client or another task's services. A client that imports a service is the canonical violation: it creates a cycle between the service and data access layers.

`lifecycle/` is the one package allowed to import every layer below it — that is what a composition root is for. `models/`, `logger/`, `distribution/` and `config/` sit below everything so they cannot import back up.

Two graphs matter here. Airflow's edges decide which task is ready to run. The Python import graph decides which layer may depend on which, and it must stay a DAG too. **Python tolerates cycles; this codebase does not**. `uv run lint-imports` enforces three kinds of contract from [`pyproject.toml`](pyproject.toml):

- **Layers**: imports point downward. Adding a new top-level package fails the contract until it is placed in the hierarchy, so every insertion is forced to declare where it sits.
- **Airflow stays in `dags/`**: no other package imports `airflow`, and a DAG module does not reach below the task factories.
- **Sibling tasks are independent**: the config, state, lifecycle, and runner modules of one task do not import those of another task in the same DAG.

### Avoiding hidden cyclic dependencies

A cycle is not a style nit. Python will import `A` while `B` is still half-initialized, so construction order becomes whoever got imported first instead of a decision the composition root made. Tests then cannot build one dependency without dragging in the other, which is how suites slide into monkeypatching and process-wide setup. The stack is a DAG so each task's lifecycle can start resources in topological order and tear them down in reverse; a cycle turns that into a race of who exists before whom.

Import Linter only sees what a contract names: **directory-sized** layers, where `clients/` must not import `services/`, and the sibling task modules listed for independence. Two modules in the same package that import each other, such as two services, still compile, still pass `uv run lint-imports`, and are still a cycle. That is the developer's job.

## Demo DAG: GitHub issues

The [manually triggered `github_issues` DAG](src/app/dags/github_issues_dag.py) reads `pallets/flask` and answers: **How many issues were created on each UTC date, in each current state, and how many comments did they receive?** It has no automatic schedule.

```text
create_buckets → fetcher ── raw {bucket, key} via XCom ──→ aggregator
```

### `create_buckets`

```text
Check raw bucket → create if missing → check processed bucket → create if missing
```

Prepares `github-raw` and `github-processed` by default. It leaves existing buckets in place and returns nothing; the DAG edge tells `fetcher` when to start.

### `fetcher`

```text
Clear workspace → fetch issues → write issues.csv → upload raw object → return {bucket, key}
```

GitHub's REST API does not expose a paginated endpoint for listing only issues. `GET /repos/{owner}/{repo}/issues` returns issues and pull requests together, and it has no query parameter that excludes pull requests. With the default config the fetch continues until either **180 issues have been kept** or **10 pages have been requested**, and it stops sooner when GitHub has no further page. Each page holds up to 100 entries. A shorter result is still a valid report.

The Airflow task body is deliberately small. The `return` is important: it publishes the raw object's location for the next task.

```python
@task(task_id=FETCH_AIRFLOW_TASK_ID)
async def fetch_github_issues() -> StoredObject:
    """Fetch issues and upload the raw CSV."""
    async with create_fetch_task_runner(dag_run_id=_require_dag_run_id()) as task_runner:
        return await task_runner.run()
```

Here is the body of [`FetchTaskRunner.run()`](src/app/task_runner/github_issues/github_issues_fetch_task_runner.py). This is the place to change the order of work; changing how an issue is filtered or a CSV is encoded belongs in the corresponding service.

```python
self._services.issue_csv_writer.clear()
issues: list[GithubIssueInfo] = await self._services.github_adapter.get_issues()
path: Path = self._services.issue_csv_writer.write(issues)
return self._services.raw_object_uploader.upload(path)
```

These are the fetcher's files. A DAG has one declaration module; each task in it has a config, a state module, a lifecycle module, and a runner.

```text
src/app/
  dags/github_issues_dag.py                                     # task bodies and edges
  config/github_issues/github_issues_fetch_task_config.py       # FetchTaskConfig
  state/github_issues/github_issues_fetch_task_state.py         # clients, services, state
  lifecycle/github_issues/github_issues_fetch_task_lifecycle.py # factory and callbacks
  task_runner/github_issues/github_issues_fetch_task_runner.py  # run() orders the work
```

The [fetch state](src/app/state/github_issues/github_issues_fetch_task_state.py) declares those categories in the order the module does. `FetchTaskClients` holds the raw I/O clients (`S3Client`, `GithubClient`). `FetchTaskServices` holds the GitHub adapter and the service classes (`IssueCsvWriter`, `RawObjectUploader`). `FetchTaskState` keeps those two groups, plus the log manager. The runner is given `services` only. [The factory](src/app/lifecycle/github_issues/github_issues_fetch_task_lifecycle.py) wires them.

```python
@dataclass(frozen=True, slots=True)
class FetchTaskClients:
    """..."""

    s3: S3Client
    github: GithubClient


@dataclass(frozen=True, slots=True)
class FetchTaskServices:
    """..."""

    github_adapter: GithubAdapter
    issue_csv_writer: IssueCsvWriter
    raw_object_uploader: RawObjectUploader


@dataclass(frozen=True, slots=True)
class FetchTaskState:
    """..."""

    clients: FetchTaskClients
    services: FetchTaskServices
    log_manager: LogManager
```

### `aggregator`

```text
Clear workspace → download raw CSV → group in DuckDB → upload processed CSV → return {bucket, key}
```

The [aggregation query](src/app/services/aggregation/issue_daily_stats.py) groups by **UTC creation date and issue state**, sums comments, and takes their unrounded mean. The raw object's key supplies the processed key's repository and run-ID suffix. Both CSVs travel through object storage; neither travels through XCom. A retry of `aggregator` therefore reads the raw CSV already in storage; it does not send another GitHub request. See the [per-task runner guide](src/app/task_runner/github_issues/README.md) for the detailed flows.

### Demo configuration

`GITHUB_ISSUES__MAX_ISSUES` defaults to `180` (range `1–1000`). `GITHUB_ISSUES__MAX_PAGES` defaults to `10` (range `1–10`). The fetch stops at either limit, and sooner when GitHub has no further page.

The fetch task reads the DagRun id with `get_current_context()` and passes it to `create_fetch_task_runner`. That id is the raw object's key suffix, so a retry of the same DagRun writes the same key. A blank id fails in the factory before any client starts, adhering to the fail-fast principle. Aggregate does not read the id again; it copies the suffix from the raw object's key.

`GITHUB_ISSUES__TEMP_DIR` is scratch space. Fetch and aggregate **clear its contents**. Give concurrent Airflow task instances isolated local storage. The reports that must survive a retry belong in object storage.

### Two reports from a run of pallets/flask on 12 December 2026

These are the reports from the [laptop run below](#running-locally) of `pallets/flask` on 12 December 2026, not a fixed GitHub dataset. The command requested up to 180 issues. The blocks below are the first 5 lines of each file, and the line after them is `...`. The complete files are [raw.csv](docs/examples/github-issues/raw.csv) and [processed.csv](docs/examples/github-issues/processed.csv). Both keys belong to that same DagRun; characters such as `:` and `+` in its ID are replaced with `-` in the key.

**Raw:** `s3://e2e-raw-257f0d8dabbd44719dfbc891262704e0/issues/pallets-flask/manual__2026-12-12T15-49-55.474909-00-00.csv`

```csv
issue_number,created_at,state,comments,labels
6190,2026-11-17T21:12:30+00:00,closed,1,"[""rejected AI""]"
6188,2026-11-14T15:28:36+00:00,closed,1,"[""rejected AI""]"
6187,2026-11-12T16:26:38+00:00,closed,1,"[""rejected AI""]"
6186,2026-11-11T09:07:27+00:00,closed,0,"[""rejected AI""]"
...
```

**Processed:** `s3://e2e-processed-257f0d8dabbd44719dfbc891262704e0/issue-daily-stats/pallets-flask/manual__2026-12-12T15-49-55.474909-00-00.csv`

```csv
created_date,state,issue_count,total_comments,avg_comments
2024-03-01,closed,1,1,1.0
2024-03-05,closed,1,0,0.0
2024-03-06,closed,1,1,1.0
2024-03-08,closed,1,4,4.0
...
```

For `2024-03-01` / `closed`, the [stored raw CSV](docs/examples/github-issues/raw.csv) has 1 issue, and its comment count is 1, so `total_comments=1` and `avg_comments=1.0`.

## Layout

| Path | Contents |
| --- | --- |
| `src/app/dags/` | One module per DAG: task declarations and edges. The only package that imports Airflow |
| `src/app/lifecycle/` | The generic `LifecycleManager`, teardown and SIGTERM helpers |
| `src/app/lifecycle/<dag_name>/` | One composition root per task: the `create_<task>_task_runner` factory and its callbacks |
| `src/app/task_runner/<dag_name>/` | One runner per task: orchestrates the services of that task |
| `src/app/state/<dag_name>/` | One module per task: its typed clients, services, and state |
| `src/app/config/` | Pydantic settings shared by tasks, one model per resource, and immutable identity constants |
| `src/app/config/<dag_name>/` | The DAG and task IDs, and one config per task |
| `src/app/logger/` | `LogManager`, the factory for injectable structured child loggers |
| `src/app/distribution/` | Installed dist metadata for the `app` import (`app.version`) |
| `src/app/models/` | Shared models, including the ones tasks pass through XCom |
| `src/app/clients/` | Data access clients for databases, object storage, external APIs, and SDKs |
| `src/app/services/` | Business services; what a runner calls |
| `Dockerfile` | Production image. The default command is Airflow's `execute_workload` |

Each `src/app/` directory has its own README explaining what belongs there. [Clients](src/app/clients/README.md), [services](src/app/services/README.md), and [models](src/app/models/README.md) are reusable across tasks and DAGs, so they stay outside the per-DAG packages.

## Add a DAG or task

1. Define the DAG/task IDs and a task config under `config/<dag_name>/`. Declare only the settings this task owns.
2. In `state/<dag_name>/`, declare its clients, services, and state together. In `lifecycle/<dag_name>/`, add the factory and callbacks that build, start, and close those dependencies.
3. Implement the business steps as services. In `task_runner/<dag_name>/`, write `run()` in the order those services should execute.
4. Register the task and its edges in `dags/<dag_name>_dag.py`. Return a small shared model if a downstream task needs an XCom. Mirror the new component under `tests/unit/` and document the flow in its runner package.

An Airflow task does not import another task's config, state, lifecycle, or runner. That includes two tasks in the same DAG. A second DAG gets its own packages under `config/<dag_name>/`, `state/<dag_name>/`, `lifecycle/<dag_name>/`, and `task_runner/<dag_name>/`. Re-export those types from that DAG's package only, not from the top-level `app.config`, `app.state`, `app.lifecycle`, or `app.task_runner` barrels. When a second task module exists in one of those packages, add it to that package's import-linter independence contract. A client or service class that two tasks both use stays in `clients/` or `services/`, and each task composes it in its own state file. The [DAG conventions](.cursor/rules/dags.mdc) show the forbidden imports, and cover naming, exports, the runner guide, and choosing an image.

## Lifecycle

### One manager for every Airflow task

The generic [`LifecycleManager`](src/app/lifecycle/README.md) is reused across Airflow tasks, not shared between them. Each invocation calls its own factory, `create_<task>_task_runner`. That function validates config, creates a manager, and supplies four callbacks:

- **Build state** constructs that Airflow task's clients and services. Nothing connects yet.
- **Start resources** opens those clients in dependency order.
- **Tear down resources** closes them in reverse. A failed startup still enters teardown. A failed close is logged, and the next close still runs.
- **Build runner** gives the runner that Airflow task's services and a logger.

The class stays generic because those callbacks are the only place that knows which clients, adapters, and services this Airflow task uses.

### How a run ends

The `async with` block is the context. It scopes SIGTERM cancellation and the asyncio exception handler. SIGTERM cancels the running work, which invokes the teardown callback, and then the process can exit. A second signal can terminate a teardown that does not finish.

### Logging before the block

The factory installs `sys.excepthook` and appends a warning-level stdlib handler before it enters the `async with` block. Config validation and object construction happen before that block yields, so a failure there is still logged. The handler does not remove Airflow's handlers and does not change the root level. Leaving the block restores only the SIGTERM handler and the asyncio exception handler. The process hook stays, so a failure after the clients are closed is still recorded.

## Airflow Task Configuration

Each Airflow task loads a validated `AirflowTaskSettings` subclass at execution time. The shared fields are `ENV` and `logger` (`LOGGER__`). A subclass lists any further prefixes on `owned_env_prefixes`. `OBJECT_STORAGE__` is an example a subclass adds when that Airflow task uses object storage, not a shared field. A subclass may also list exact env names, which have no prefix, on `owned_env_keys`. Unrelated prefixes are ignored; a typo inside an owned prefix fails before resource startup.

[`.env.example`](.env.example) shows example overrides for the demo DAG included in this template: endpoint, credentials, buckets, an optional token, and local overrides. Those values are demonstrative. The file is **not** a prerequisite for the isolated laptop demo. The [config guide](src/app/config/README.md) describes the model and validation rules.

## Structured JSON logging

### Fields an observability platform can filter

Every application line is one JSON object. An observability platform can index the keys directly, without a custom parser. Groundcover, Datadog, and Grafana are examples of observability platforms that do this.

Each line carries `dag_id`, `airflow_task`, `env`, `instance`, `app.version`, `level`, a UTC `ts`, and the event name in `msg`. This line is from the [published run](#full-dag-run-log):

```json
{"context": "LifecycleManager", "env": "dev", "dag_id": "github_issues", "airflow_task": "create_buckets", "instance": "eccb9f1190f6", "app.version": "1.0.0", "level": "info", "ts": "2026-12-12T15:49:58.596770Z", "msg": "lifecycle.task_runner.creating"}
```

A rule in such a platform on `dag_id` and `airflow_task` selects one DagRun's task without reading the message text.

### One context per child logger

`LogManager` builds an injected child logger for each component. `context` is that child's name, so a rule in such a platform, or a grep on `"context": "GithubAdapter"`, returns only that component. The same run includes:

```json
{"context": "GithubAdapter", "owner": "pallets", "repo": "flask", "count": 180, "env": "dev", "dag_id": "github_issues", "airflow_task": "fetcher", "instance": "eccb9f1190f6", "app.version": "1.0.0", "level": "info", "ts": "2026-12-12T15:50:05.023351Z", "msg": "github_adapter.issues.fetched"}
```

There is no import-time application logger and no global `structlog.configure()` call. That is what lets a test inject a mock child logger and assert the specific events that component wrote.

### Airflow keeps its own messages

Airflow's framework lines stay in Airflow's own format. `LogManager` does not emit them. These two lines are from the same run. Each names an Airflow logger in brackets and has no `context` field:

```text
2026-12-12T15:49:54.948904Z [info     ] Pool status: NullPool          [airflow.utils.db] loc=db.py:734
2026-12-12T15:49:55.616846Z [info     ] [DAG TEST] starting task_id=create_buckets map_index=-1 [airflow.sdk.definitions.dag] loc=dag.py:1540
```

That split is deliberate. The task factory appends a handler and leaves Airflow's handlers and the root log level in place. Airflow's supervisor keeps its own schema, `level` and `event`, on its socket. The template's lines use `msg` and `ts` and are copied into the task log as text. Taking over Airflow's stream would replace the log the executor already owns. See [Logging: hooks and bridges](src/app/logger/README.md#hooks-and-bridges) for that boundary, and the [full DAG run log](#full-dag-run-log) for both kinds of line together.

## Running locally

### Requirements

Start Docker and allow outbound access to GitHub and the container registries. On Windows, use Docker Desktop in Linux-container mode. For native development, use Python 3.14 and [uv](https://docs.astral.sh/uv/). Run the blocks below from the repository root.

### Run the demo DAG once

This walkthrough uses the real Airflow `DAG.test(use_executor=False)` through the [end-to-end test](tests/e2e/README.md). It starts disposable MinIO, initializes a fresh SQLite metadata DB, executes all three tasks with XCom, and reads both objects back. It does **not** start a scheduler or web UI, load your `.env`, or require an existing bucket.

The end-to-end test, and CI, request up to **180** live issues from `pallets/flask`, which is also the unset repository default. If GitHub's shared anonymous quota is exhausted, supply an optional `GITHUB_ISSUES__TOKEN` in your environment or wait for the quota to reset. The SDK fails on rate limits instead of sleeping through a reset. A successful demonstration means **one test passed** and `dag_run.json` says `"state": "success"`; a Docker skip is not a successful run.

#### Windows PowerShell with Docker Desktop

Build the test image, then run it with access to the Docker socket so Testcontainers can start MinIO. The fresh output directory under your home receives only the result, the log, and the two reports. They remain readable after both containers are removed.

```powershell
docker build --target e2e -t airflow-dag-template:e2e .
```

```powershell
$out = New-Item -ItemType Directory -Path (Join-Path $HOME "airflow-demo-$([guid]::NewGuid())")
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -e TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal -e GITHUB_ISSUES__TOKEN --mount "type=bind,source=$($out.FullName),target=/out" airflow-dag-template:e2e sh -ec 'pytest -q -rs tests/e2e --basetemp=/tmp/demo; cd /tmp/demo/test_*0; cp dag_run.json dag_test.log raw.csv processed.csv /out/'
if ($LASTEXITCODE -ne 0) { throw 'Demo failed; check the pytest output above.' }
Get-Content -Encoding UTF8 "$out/dag_run.json", "$out/raw.csv", "$out/processed.csv"
Get-Item "$out/dag_test.log" | Select-Object FullName, Length
```

#### Linux with uv and Docker

Use a **new** temporary directory: pytest clears its `--basetemp` before a run. The downloads and the child log stay in that directory after MinIO stops.

```sh
uv sync --frozen
out=$(mktemp -d)
uv run --frozen pytest -q -rs tests/e2e --basetemp="$out/pytest"
run=$(dirname "$out"/pytest/test_*0/dag_run.json)
cat "$run/dag_run.json" "$run/raw.csv" "$run/processed.csv"
wc -l "$run/dag_test.log"
```

### Full DAG run log

Result: `manual__2026-12-12T15:49:55.474909+00:00` — **success**. The complete child stdout and stderr, Airflow messages and application JSON, are in [dag_test.log](docs/examples/github-issues/dag_test.log). The two CSVs [shown above](#two-reports-from-a-run-of-palletsflask-on-12-december-2026) were downloaded before MinIO stopped. Pytest writes `dag_test.log` even when the test passes, so the transcript is that file, not the short pytest summary.

## Container image

The [multi-stage Dockerfile](Dockerfile) installs the locked production package without dev tools. The default image runs as `app` with a writable `/home/app/airflow` and a root-owned virtualenv. `dumb-init` is PID 1 and forwards signals.

```text
docker build -t airflow-dag-template .
```

The default command is Airflow's `execute_workload` module. **The executor supplies the workload payload**; starting the bare image without one exits with usage code 2. Use the `e2e` target above for the laptop demo. That target includes pytest and runs as root to access the mounted Docker socket; it is not the worker image.

## Production deploy

Make the DAG discoverable by your Airflow DAG processor and the installed package available to the task runtime. Supply storage settings and secrets to the task processes; give temporary files writable, task-local space. Airflow manages task state, dependencies, and any configured retries. The image is not a standalone scheduler, and this repository does not provision an Airflow deployment or publish the image.

## Testing

- **[Unit](tests/unit/README.md)**: offline tests for configs, clients, services, runners, the DAG graph and lifecycle. Dependencies are injected; importing the DAG for the graph test does not run its tasks.
- **[Integration](tests/integration/README.md)**: real S3 operations and individual task factories against Testcontainers MinIO. GitHub uses a mock transport.
- **[End-to-end](tests/e2e/README.md)**: the complete one-shot DagRun against live GitHub and MinIO. The [laptop instructions](#run-the-demo-dag-once) retain its output. Native Windows skips this module because Airflow's DB models require `fcntl`.

```text
uv run --frozen pytest tests/unit -q
uv run --frozen pytest tests/integration -q
```

## Linting and type checking

```text
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run lint-imports
```

[Ruff](https://docs.astral.sh/ruff/) checks formatting and Python conventions, [Pyright](https://microsoft.github.io/pyright/) checks application and test types in strict mode, and [Import Linter](https://import-linter.readthedocs.io/) checks architectural boundaries. Their configuration lives in [pyproject.toml](pyproject.toml).

## Pre-commit hooks

Once per developer clone:

```text
uv sync --frozen
uv run pre-commit install
```

The [hooks](.pre-commit-config.yaml) run the same four static checks and the locked dependency audit. Formatting is checked, not silently rewritten; the audit needs network access to the advisory service.

## CI

[CI](.github/workflows/ci.yml) runs on pushes and pull requests to `main`. **Test / unit**, **Test / integration**, and **Test / e2e** have separate logs and durations; one failure does not cancel its siblings. Only the e2e pytest step receives the Actions token as `GITHUB_ISSUES__TOKEN`.

The lint job runs the static checks above. The image job verifies the default user and command, imports the demo DAG, and checks the no-payload exit code. The separate [Audit workflow](.github/workflows/audit.yml) checks the lockfile on pushes, pull requests, and a weekly schedule; [Dependabot](.github/dependabot.yml) checks dependency and Actions updates. Neither workflow deploys a DAG.
