"""One GitHub issue, reduced to the columns the raw CSV stores."""

from datetime import datetime
from typing import NamedTuple


class GithubIssueInfo(NamedTuple):
    """One issue, after pull requests have been removed.

    A ``NamedTuple`` rather than a Pydantic model: the values are already validated by
    the SDK's response model, so this is an immutable record for passing between the
    adapter that produces it and the writer that consumes it.

    Attributes:
        issue_number: GitHub issue number.
        created_at: When the issue was opened, as GitHub reported it.
        state: ``open`` or ``closed``.
        comments: Number of comments on the issue.
        labels: Label names, in the order GitHub returned them.
    """

    issue_number: int
    created_at: datetime
    state: str
    comments: int
    labels: tuple[str, ...]
