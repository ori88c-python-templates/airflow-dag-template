"""The location of one object, small enough to travel through XCom."""

from typing import TypedDict


class StoredObject(TypedDict):
    """Bucket and key of an object another task will read.

    A ``TypedDict`` rather than a dataclass so the fetch task can return it directly.
    Airflow stores that return value as JSON. The aggregate task receives the same
    two fields and does not have to parse a URI.

    Attributes:
        bucket: Bucket that holds the object.
        key: Object key inside ``bucket``.
    """

    bucket: str
    key: str
