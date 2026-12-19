# dags

DAG modules. Airflow discovers them from this package. Each file declares one DAG.

## Table of Contents

- [Belongs here](#belongs-here)
- [Does not belong here](#does-not-belong-here)

## Belongs here

- `<dag_name>_dag.py`. It imports `dag` and `task` from `airflow.sdk` and that DAG's task
  factories from `app.lifecycle.<dag_name>`. Task ids come from `app.config.<dag_name>`.
  An XCom model, such as `StoredObject`, comes from `app.models`. A task body is the factory
  and `run()`.
  A task that publishes a value returns the runner's result:

```python
async with create_buckets_task_runner() as task_runner:
    await task_runner.run()

async with create_fetch_task_runner(dag_run_id=_require_dag_run_id()) as task_runner:
    return await task_runner.run()
```

- The edges between those tasks. The demo DAG creates the buckets, then fetches, then
  aggregates, with `schedule=None` and `catchup=False`. Aggregate receives the raw
  object's location and returns the processed object's location.
- A module-level call of the decorated function so the DAG object exists when Airflow parses
  the file.

`__init__.py` defines no DAG and does not import the modules. Importing a DAG module is what
builds its DAG object.

## Does not belong here

- Config construction, clients, services, `LifecycleManager`, or `close_resource`.
- Business logic. That belongs in a service, and the order of steps belongs in the task runner.
- Airflow Variables, Connections read at parse time, or any import of `airflow` outside this
  package.
