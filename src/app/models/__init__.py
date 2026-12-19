"""Domain models shared across the application."""

from app.models.github.github_issue_info import GithubIssueInfo
from app.models.object_storage.stored_object import StoredObject

__all__ = [
    "GithubIssueInfo",
    "StoredObject",
]
