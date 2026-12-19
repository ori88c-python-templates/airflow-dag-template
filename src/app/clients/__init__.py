"""Clients for external resources: the application's data access layer."""

from app.clients.duckdb.duckdb_client import DuckDbClient
from app.clients.github.github_client import GithubClient
from app.clients.object_storage.s3_client import S3Api, S3Client

__all__ = [
    "DuckDbClient",
    "GithubClient",
    "S3Api",
    "S3Client",
]
