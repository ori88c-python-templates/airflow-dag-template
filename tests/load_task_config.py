"""Build task configs the way production does, minus the working directory's ``.env``."""

from pathlib import Path

from app.config.github_issues import AggregateTaskConfig, FetchTaskConfig

_FETCH_REQUIRED_ENV = (
    "OBJECT_STORAGE__ACCESS_KEY_ID=test-access-key\n"
    "OBJECT_STORAGE__SECRET_ACCESS_KEY=test-secret-key\n"
)


def fetch_settings_env(*lines: str) -> str:
    """Return dotenv text that satisfies the fetch task's required settings.

    Args:
        *lines: Extra lines, each already ending in a newline when the caller wants one.
            A line without a trailing newline is still terminated.

    Returns:
        The required object-storage keys, followed by ``lines``.
    """
    extra = "".join(line if line.endswith("\n") else f"{line}\n" for line in lines)
    return _FETCH_REQUIRED_ENV + extra


def load_fetch_task_config(env_file: Path | None = None) -> FetchTaskConfig:
    """Load fetch configuration from the process environment and ``env_file`` only.

    A developer's own ``.env`` must neither change what a test sees nor fail it. The
    process environment still applies, exactly as in production. The env file has to
    supply the object-storage keys. The DagRun id is not configuration.

    Args:
        env_file: Dotenv file to read, or ``None`` to read none at all.

    Returns:
        The validated fetch configuration.
    """
    # pydantic-settings accepts `_env_file` at runtime, but the dataclass transform pyright
    # sees only declares the model's fields.
    return FetchTaskConfig(_env_file=env_file)  # pyright: ignore[reportCallIssue]


def load_aggregate_task_config(env_file: Path | None = None) -> AggregateTaskConfig:
    """Load aggregate configuration from the process environment and ``env_file`` only.

    Args:
        env_file: Dotenv file to read, or ``None`` to read none at all.

    Returns:
        The validated aggregate configuration.
    """
    # pydantic-settings accepts `_env_file` at runtime, but the dataclass transform pyright
    # sees only declares the model's fields.
    return AggregateTaskConfig(_env_file=env_file)  # pyright: ignore[reportCallIssue]
