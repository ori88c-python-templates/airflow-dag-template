# state

One module per task. That module declares the task's clients, services, and state, the same way
a single-run template declares all three in one file.

## Table of Contents

- [Belongs here](#belongs-here)
- [Does not belong here](#does-not-belong-here)
- [Why its own package](#why-its-own-package)
- [Adding a client or service](#adding-a-client-or-service)

## Belongs here

- `<dag_name>/<dag_name>_<task>_task_state.py`, declaring `<Task>Clients`, `<Task>Services`, and
  `<Task>State`. Frozen and slotted. The fetch task's file lists `GithubClient`,
  `GithubAdapter`, `IssueCsvWriter`, and `RawObjectUploader`. The create-buckets task
  lists `S3Client` and `BucketEnsurer`. The aggregate task lists `S3Client` and
  `DuckDbClient`, and the workspace, downloader, daily statistics, and processed uploader.
- A re-export of those three dataclasses from `<dag_name>/__init__.py`.

Callers in another package import `from app.state.<dag_name> import FetchTaskServices`. This
package's top-level `__init__.py` re-exports nothing. Modules inside a state module import
siblings by module path.

## Does not belong here

- The task runner. State does not contain it and does not import it. The composition root
  builds the runner from `state.services` after startup.
- Another task's clients or services. A task that does not call GitHub does not list
  `GithubClient`.
- Constructing clients or services. `lifecycle/` is the composition root.

## Why its own package

Code that consumes the state needs its type. If `FetchTaskServices` lived in `lifecycle/`, the
runner would import the composition root to name its constructor argument. That is an upward
import. The services type lives here, below the runner.

## Adding a client or service

Add a field to that task's clients or services dataclass. Client field order is startup order,
and shutdown is the reverse. The teardown callback closes them in that reverse order through
`close_resource`. Service fields are not started. Do not add the field to any other task.
