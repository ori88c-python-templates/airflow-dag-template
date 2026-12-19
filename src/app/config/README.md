# config

Pydantic models describing task configuration, and immutable identity constants that must not
be overridden by the environment.

Nothing else belongs here: no clients, no I/O, no reading of `os.environ` outside the settings
machinery.

Shared types are imported from [`__init__.py`](__init__.py):
`from app.config import AirflowTaskSettings, LoggerConfig, PACKAGE_NAME`. A task config is imported from
its DAG package: `from app.config.github_issues import FetchTaskConfig`. Modules inside
a package still import siblings by module path.

## Table of Contents

- [Shape](#shape)
- [Conventions](#conventions)
- [Validation](#validation)
- [Adding a task config](#adding-a-task-config)

## Shape

`AirflowTaskSettings` is the base every task config inherits. It owns `ENV` and `logger`. A task adds
only the resource models it reads.

```
AirflowTaskSettings
├── ENV                 Environment: local | dev | staging | prod
└── logger              LoggerConfig        MIN_LOG_LEVEL

CreateBucketsTaskConfig
└── object_storage      ObjectStorageConfig ENDPOINT_URL, ACCESS_KEY_ID,
                                            SECRET_ACCESS_KEY, REGION,
                                            RAW_BUCKET, PROCESSED_BUCKET,
                                            USE_PATH_STYLE

FetchTaskConfig
├── object_storage      ObjectStorageConfig same fields as the create-buckets task
├── github_issues       GithubIssuesConfig  REPO_URL, MAX_ISSUES, MAX_PAGES, TOKEN,
                                            REQUEST_TIMEOUT_SECONDS, USER_AGENT,
                                            TEMP_DIR
                                            OWNER and REPO are derived from REPO_URL
                                            TEMP_PATH is the absolute TEMP_DIR

AggregateTaskConfig
├── object_storage      ObjectStorageConfig same fields; downloads RAW_BUCKET,
                        uploads PROCESSED_BUCKET
└── github_issues       GithubIssuesConfig  TEMP_DIR, via TEMP_PATH
```

### Identity constants

[`app_consts.py`](app_consts.py) holds `PACKAGE_NAME`, the default GitHub user agent. It is not
a log field and not an environment variable. `dag_id` and each task id live next to that DAG's
configs (`github_issues_ids.py`). The task factories and the DAG module both import them
from `app.config.github_issues`. `LogManager` stamps `dag_id` and `airflow_task` from
those strings.

## Conventions

- Field names are `ALL_CAPS` so they read the same in code as they do in the environment.
- A duration, timeout, or TTL is an `int` whose name ends in `_SECONDS` or `_MS` for the unit
  the downstream API actually takes (`GITHUB_ISSUES__REQUEST_TIMEOUT_SECONDS`). Do not use
  `timedelta`, and do not convert under the hood (no seconds-to-ms multiply).
- Only `AirflowTaskSettings` inherits from `BaseSettings`. Resource models are plain `BaseModel`s, and
  each task config subclasses `AirflowTaskSettings` rather than `BaseSettings` directly.
- Environment variables follow the nested model path, joined by `__`, so
  `FetchTaskConfig.logger.MIN_LOG_LEVEL` comes from `LOGGER__MIN_LOG_LEVEL`. Matching is
  case-insensitive.
- Each task config declares `owned_env_prefixes`. `ENV` is always kept. A task may also list
  exact names with no prefix in `owned_env_keys`.
  Any other key is dropped, so one `.env` can hold every task's settings. A typo inside an
  owned prefix fails. A misspelled prefix is dropped too: it is indistinguishable from another
  task's key.
- Secrets are `SecretStr`, which keeps them out of reprs and `model_dump()`.
- Derived values are `@property`s, not `computed_field`s, so they are not serialised with the
  model. `OWNER` and `REPO` are the two path segments of `REPO_URL`.

## Validation

Configuration is validated once, at construction, so a bad deployment fails when the task
context builds the config, before a client is constructed. Prefer Pydantic's built-in
constraints over hand-written checks:

- Range and length constraints via `Field(ge=..., le=..., min_length=...)`.
- Closed sets via `StrEnum` (`Environment`, `LogLevel`) or `Literal`.
- Rules that span more than one field or model via `@model_validator(mode="after")`.
  `AirflowTaskSettings` rejects settings that are individually legal but wrong for production, such as
  `LOGGER__MIN_LOG_LEVEL=debug` when `ENV=prod`.

## Adding a task config

1. Add `config/<dag_name>/<dag_name>_<task>_task_config.py` subclassing `AirflowTaskSettings`.
2. Set `owned_env_prefixes` to the prefixes that task validates.
3. Nest a `BaseModel` per resource that task actually reads. A resource model used by more than
   one task stays a shared module under `config/`, not a copy.
4. Re-export the task config from `config/<dag_name>/__init__.py`, not from `config/__init__.py`.
5. Document the new variables in `.env.example`.
