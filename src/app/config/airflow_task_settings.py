"""Settings shared by every task: environment, logging, and which env keys it owns."""

from typing import ClassVar, Final, Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings.sources import EnvSettingsSource, PydanticBaseSettingsSource

from app.config.environment import Environment
from app.config.logger_config import LoggerConfig, LogLevel

_ENV_KEY: Final = "ENV"


def _is_owned_env_key(
    key: str,
    prefixes: tuple[str, ...],
    exact_keys: tuple[str, ...],
) -> bool:
    """Return whether ``key`` belongs to this task's configuration.

    ``ENV`` is always owned. A key is also owned when it is one of ``exact_keys`` or
    starts with one of ``prefixes``. A key outside that set may belong to another task
    that shares the process environment, so it is dropped rather than rejected. A typo
    inside an owned prefix still reaches Pydantic and fails.

    Args:
        key: An environment or dotenv key, in any case.
        prefixes: Uppercase prefixes this task owns, such as ``"LOGGER__"``.
        exact_keys: Uppercase env names that do not use a prefix, such as an Airflow
            context variable.

    Returns:
        True when the key should be validated for this task.
    """
    normalized = key.upper()
    if normalized == _ENV_KEY or normalized in exact_keys:
        return True
    return any(normalized.startswith(prefix) for prefix in prefixes)


def _retain_owned_env_keys(
    source: EnvSettingsSource,
    prefixes: tuple[str, ...],
    exact_keys: tuple[str, ...],
) -> None:
    """Drop env keys this task does not own, before Pydantic validates the rest.

    Args:
        source: An env or dotenv source that has already loaded its key-value mapping.
            Dotenv sources are a subclass, so the same filter covers both.
        prefixes: Uppercase prefixes passed to :func:`_is_owned_env_key`.
        exact_keys: Uppercase env names passed to :func:`_is_owned_env_key`.
    """
    source.env_vars = {
        key: value
        for key, value in source.env_vars.items()
        if _is_owned_env_key(str(key), prefixes, exact_keys)
    }


class AirflowTaskSettings(BaseSettings):
    """Environment and logging settings every Airflow task config includes.

    Subclasses set :attr:`owned_env_prefixes` to the env prefixes they validate.
    ``ENV`` is always included. Keys with any other prefix are ignored so one ``.env``
    can hold every task's settings. Unknown keys inside an owned prefix still fail.

    Only task configs inherit from ``BaseSettings``. Resource models stay plain
    ``BaseModel``s nested on the task config that uses them.

    Attributes:
        ENV: The deployment environment.
        logger: Structured logging settings.
    """

    model_config = SettingsConfigDict(
        env_prefix="",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="forbid",
    )

    owned_env_prefixes: ClassVar[tuple[str, ...]] = ("LOGGER__",)
    owned_env_keys: ClassVar[tuple[str, ...]] = ()

    ENV: Environment = Environment.DEV
    logger: LoggerConfig = Field(default_factory=LoggerConfig)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Keep init values, then env and dotenv keys this task owns.

        ``_env_file`` has already been applied to ``dotenv_settings``, so tests can
        point at a temp file or at no file without this method rebuilding the source.

        Args:
            settings_cls: The task config class being constructed.
            init_settings: Values passed to the constructor.
            env_settings: The process environment.
            dotenv_settings: The dotenv file selected for this construction.
            file_secret_settings: The secrets directory. This template does not use it.

        Returns:
            The sources, with foreign env prefixes removed from the env and dotenv ones.
        """
        raw_prefixes = getattr(settings_cls, "owned_env_prefixes", ())
        prefixes = tuple(str(prefix) for prefix in raw_prefixes)
        raw_keys = getattr(settings_cls, "owned_env_keys", ())
        exact_keys = tuple(str(key).upper() for key in raw_keys)
        if isinstance(env_settings, EnvSettingsSource):
            _retain_owned_env_keys(env_settings, prefixes, exact_keys)
        if isinstance(dotenv_settings, EnvSettingsSource):
            _retain_owned_env_keys(dotenv_settings, prefixes, exact_keys)
        return init_settings, env_settings, dotenv_settings, file_secret_settings

    @model_validator(mode="after")
    def _enforce_production_invariants(self) -> Self:
        """Reject configurations that are individually valid but wrong for production.

        Each resource model can only validate itself. Rules that span models, such as
        "debug logging is never acceptable in production", have to live here.

        Returns:
            The validated model.

        Raises:
            ValueError: If ``ENV`` is ``prod`` and a setting is unsafe for production.
        """
        if self.ENV is not Environment.PROD:
            return self

        if self.logger.MIN_LOG_LEVEL is LogLevel.DEBUG:
            raise ValueError(
                "LOGGER__MIN_LOG_LEVEL=debug is not allowed when ENV=prod: "
                "debug logging risks writing sensitive payloads to the log stream."
            )

        return self
