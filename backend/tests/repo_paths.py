"""Path helpers for tests that need the repository checkout."""

from pathlib import PurePath


def ancestor(path: PurePath, level: int) -> PurePath | None:
    """Return ``path.parents[level]``, or None when the path is not that deep.

    In the backend image the tests sit at /app/tests, so the repository root
    (three levels up in a checkout) does not exist there.
    """
    parents = path.parents
    return parents[level] if level < len(parents) else None
