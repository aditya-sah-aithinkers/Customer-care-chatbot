"""Finding the repository root from a test file, inside and outside the backend image.

In the backend image the tests live at /app/tests, so a folder as high up as the root of a
checkout does not exist; the lookup must say so instead of raising at import time.
"""

from pathlib import PurePosixPath, PureWindowsPath

from repo_paths import ancestor


def test_checkout_layout_returns_the_repository_root():
    test_file = PurePosixPath("/home/dev/FDE_new/backend/tests/test_x.py")
    assert ancestor(test_file, 2) == PurePosixPath("/home/dev/FDE_new")


def test_backend_image_layout_has_no_repository_root():
    assert ancestor(PurePosixPath("/app/tests/test_x.py"), 3) is None


def test_windows_drive_root_is_the_last_ancestor():
    test_file = PureWindowsPath("C:/app/tests/test_x.py")
    assert ancestor(test_file, 2) == PureWindowsPath("C:/")
    assert ancestor(test_file, 3) is None


def test_level_zero_is_the_containing_folder():
    assert ancestor(PurePosixPath("/app/tests/test_x.py"), 0) == PurePosixPath("/app/tests")
