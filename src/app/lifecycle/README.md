# lifecycle

The composition root. This is the only place that constructs dependencies and wires them to each
other, and the only place that knows the order resources must start and stop in.

## Table of Contents

- [Belongs here](#belongs-here)
- [Does not belong here](#does-not-belong-here)
- [Why a composition root](#why-a-composition-root)
- [The task context](#the-task-context)
- [Ordering](#ordering)
- [SIGTERM](#sigterm)

## Belongs here

- `LifecycleManager`, the generic composition root. It receives an already validated config and
  four callbacks: build the state, init resources, tear them down, and build the runner.
  DAG modules do not construct it. A task factory does. Tests may construct it and pass
  the callbacks.
- One module per task under `lifecycle/<dag_name>/`. It declares those callbacks and exposes
  `create_<task>_task_runner`. DAG files import that factory from the DAG package.
- `close_resource`, which logs a failed `stop` and lets shutdown continue.
- `cancel_on_sigterm`, which turns SIGTERM into cancellation of the running task for the
  lifetime of the context.

## Does not belong here

- Business logic. The runner decides order; services do the work.
- Reading configuration from the environment. The factory builds the task config and passes it
  in. `LifecycleManager` never builds one.

## Why a composition root

Every component declares its dependencies in its `__init__` and receives them. Something has to
actually construct that graph, and concentrating it in one place is what keeps it out of everywhere
else. Nothing else in `src/app` calls a constructor for a client, a service, a task runner, or
a logger. Tests are the other place that builds those objects, and they pass them in. That is
what keeps the app free of global state and testable without patching.

The manager is generic because the tasks differ in config, state, and runner. The callbacks are
the difference. The order of logging, signal handling, init, yield, teardown, and flush is shared.

## The task context

A DAG task is:

```python
async with create_fetch_task_runner(dag_run_id=_require_dag_run_id()) as task_runner:
    return await task_runner.run()
```

The DAG module reads the DagRun id. The factory rejects a blank `dag_run_id` before it
builds config or opens a client. A task that publishes nothing awaits `run()` and does
not return it, and a task that does not need a DagRun id calls its factory with no
arguments. Fetch returns the raw object's bucket and key. Aggregate takes that object
into `run()` and returns the processed object's bucket and key. It copies the run-id
suffix from the raw key.

On entry, `create_task_runner` builds the task state (no I/O), scopes the asyncio exception
handler and the SIGTERM handler to the block, opens every client, and only then builds the
runner. The state itself never leaves this package. The runner receives that task's services
only. On exit the teardown callback closes the clients, then the log manager is flushed, then
both handlers are restored. Teardown runs however the block ends: a normal exit, an exception
from the run, a failure partway through startup, Ctrl+C, or SIGTERM.

Before that context, the factory calls `install_process_logging` unless a test turns it off.
That installs `sys.excepthook` and appends the stdlib handler. It does not remove handlers
already on the root, and it does not change the root level. The context itself still scopes
only the SIGTERM handler and the asyncio exception handler.

## Ordering

Startup runs in topological order: a resource is opened only after everything it depends on is.
Shutdown runs the exact reverse. Declare fields on the task's clients dataclass in that same
order.

Startup sits inside the same `try` as the run, so a client that fails to start still triggers
teardown of the ones that did. Every client's `stop()` must therefore be safe when its `start()`
never ran or failed.

Each close is independent. A `stop()` that raises is logged as `lifecycle.resource.stop_failed`
and shutdown continues with the next resource. Close each client with `close_resource` from the
task's teardown callback. The log manager is flushed after that callback returns, including when
the callback raises. Everything else logs through it, so draining it earlier would discard the
failure record.

## SIGTERM

Python's default SIGTERM disposition kills the process without running `finally` blocks.
Kubernetes sends SIGTERM to evict a task's Pod, and `docker stop` sends it too, so without
handling every client would be left open.

`cancel_on_sigterm` applies the pattern `asyncio.run` already uses for Ctrl+C. The first SIGTERM
cancels the task, so `CancelledError` unwinds through teardown like any other exception, and the
task then raises `SystemExit(143)` (`128 + SIGTERM`). The handler puts the previous disposition back as
it fires, so a second SIGTERM kills a teardown that hangs, just as a second Ctrl+C does.
