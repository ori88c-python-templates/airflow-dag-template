"""Configuration for fetching issues from one GitHub repository."""

import tempfile
from pathlib import Path
from typing import Final, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    SecretStr,
    field_validator,
    model_validator,
)

from app.config.app_consts import PACKAGE_NAME

_GITHUB_HOST: Final = "github.com"
_REPO_PATH_SEGMENTS: Final = 2
_TEMP_DIR_NAME: Final = "github-issues"
_DOT_SEGMENTS: Final = frozenset({".", ".."})


def _default_temp_dir() -> str:
    """Return the process temp directory plus ``github-issues``.

    ``tempfile.gettempdir`` reads ``TEMP`` or ``TMP`` on Windows and ``TMPDIR`` or
    ``/tmp`` on Linux, at the moment the config is built.

    Returns:
        An absolute directory path.
    """
    return str(Path(tempfile.gettempdir()) / _TEMP_DIR_NAME)


class GithubIssuesConfig(BaseModel):
    """Which repository to read, how many issues, and how to reach GitHub.

    Unknown fields are rejected so a typo under ``GITHUB_ISSUES__`` fails the fetch task
    instead of being dropped by this nested model.

    Attributes:
        REPO_URL: Browser URL of the repository, e.g. ``https://github.com/pallets/flask``.
            A URL rather than ``owner/name`` because that is what a human copies from the
            address bar. ``OWNER`` and ``REPO`` are derived from it.
        MAX_ISSUES: How many issues to keep after pull requests are skipped. Pagination
            stops once this many issues are in hand.
        MAX_PAGES: How many GitHub issue pages to request. Each page holds up to 100
            mixed issues and pull requests. The fetch stops at this many pages even
            when fewer than ``MAX_ISSUES`` real issues have been kept. The range is
            1-10 so a typo cannot walk a large repository.
        TOKEN: Optional personal access token. Never logged.
        REQUEST_TIMEOUT_SECONDS: httpx2 timeout for every GitHub request. ``githubkit``
            defaults to no timeout at all, which would let a stalled connection hang the
            run forever.
        USER_AGENT: Value sent as the HTTP user agent. Defaults to the package name.
            Override with ``GITHUB_ISSUES__USER_AGENT``. Never empty.
        TEMP_DIR: Directory for the temporary issues CSV. When
            ``GITHUB_ISSUES__TEMP_DIR`` is unset, this is the process temp directory
            plus ``github-issues``, chosen when the config is built. A relative value
            is resolved against the working directory at that same moment.
    """

    model_config = ConfigDict(extra="forbid")

    REPO_URL: HttpUrl = HttpUrl("https://github.com/pallets/flask")
    MAX_ISSUES: int = Field(default=180, ge=1, le=1000)
    MAX_PAGES: int = Field(default=10, ge=1, le=10)
    TOKEN: SecretStr | None = None
    REQUEST_TIMEOUT_SECONDS: int = Field(default=10, ge=1)
    USER_AGENT: str = Field(default=PACKAGE_NAME, min_length=1)
    TEMP_DIR: str = Field(default_factory=_default_temp_dir)

    @field_validator("TEMP_DIR")
    @classmethod
    def _resolve_temp_dir(cls, value: str) -> str:
        """Reject a bad temp directory and return it as an absolute path.

        Args:
            value: The raw directory setting, or the runtime default.

        Returns:
            The absolute directory path.

        Raises:
            ValueError: If the value is blank, contains an empty segment, or contains
                ``.`` or ``..``.
        """
        segments = _directory_segments(value)
        if not segments:
            raise ValueError("GITHUB_ISSUES__TEMP_DIR must name a directory.")
        if any(segment == "" for segment in segments):
            raise ValueError("GITHUB_ISSUES__TEMP_DIR must not contain empty segments.")
        if any(segment in _DOT_SEGMENTS for segment in segments):
            raise ValueError("GITHUB_ISSUES__TEMP_DIR must not contain '.' or '..'.")
        path = Path(value.strip())
        if not path.is_absolute():
            path = Path.cwd() / path
        return str(path.resolve())

    @model_validator(mode="after")
    def _require_repository_url(self) -> Self:
        """Reject URLs that do not point at exactly one GitHub repository.

        Returns:
            The validated model.

        Raises:
            ValueError: If the host is not ``github.com``, or the path is not
                ``owner/name``.
        """
        if self.REPO_URL.host != _GITHUB_HOST:
            raise ValueError(f"GITHUB_ISSUES__REPO_URL must point at {_GITHUB_HOST}.")
        if len(self._path_segments()) != _REPO_PATH_SEGMENTS:
            raise ValueError(
                "GITHUB_ISSUES__REPO_URL must name an owner and a repository, "
                f"e.g. https://{_GITHUB_HOST}/pallets/flask."
            )
        return self

    @property
    def OWNER(self) -> str:
        """The repository owner's login, as the GitHub API expects it.

        Returns:
            The first path segment of ``REPO_URL``.
        """
        return self._path_segments()[0]

    @property
    def REPO(self) -> str:
        """The repository name, as the GitHub API expects it.

        Returns:
            The second path segment of ``REPO_URL``.
        """
        return self._path_segments()[1]

    @property
    def TEMP_PATH(self) -> Path:
        """The absolute temp directory the CSV writer clears and writes into.

        Returns:
            ``TEMP_DIR`` as a path.
        """
        return Path(self.TEMP_DIR)

    def _path_segments(self) -> list[str]:
        """Split the URL path into its non-empty segments.

        A trailing slash (``https://github.com/pallets/flask/``) is a common copy-paste
        artefact and yields the same two segments.

        Returns:
            The path segments, in order.
        """
        path = self.REPO_URL.path or ""
        return [segment for segment in path.split("/") if segment]


def _directory_segments(value: str) -> list[str]:
    """Split a directory string into segments.

    A leading slash is the root marker, not a name. An internal ``//`` still yields
    an empty segment so the validator can reject it.

    Args:
        value: The raw directory setting.

    Returns:
        The directory segments, in order. Empty when the value is blank.
    """
    normalized = value.strip().replace("\\", "/")
    if not normalized:
        return []
    parts = normalized.rstrip("/").split("/")
    if normalized.startswith("/"):
        parts = parts[1:]
    return parts
