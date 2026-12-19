"""Filesystem-level utilities."""

from __future__ import annotations

import errno
import os
import sys
import tempfile
from functools import lru_cache


@lru_cache(maxsize=32)
def is_case_sensitive(directory: str) -> bool:
    """Return True if the filesystem at *directory* is case-sensitive.

    The result is probed by creating a temporary file with a mixed-case name
    and checking whether the swapped-case counterpart resolves to the same
    inode.  The outcome is cached per directory string.

    Falls back to an OS-level heuristic when probing fails (e.g. read-only
    filesystem, permission error).
    """
    try:
        with tempfile.NamedTemporaryFile(
            prefix="PBrEnAmEr_", dir=directory, delete=False
        ) as f:
            tmp = f.name
        try:
            alt = os.path.join(directory, os.path.basename(tmp).swapcase())
            return not os.path.exists(alt)
        finally:
            os.unlink(tmp)
    except OSError:
        # Cannot probe: Windows and macOS default filesystems are
        # case-insensitive; Linux defaults are case-sensitive.
        return sys.platform not in ("win32", "darwin")


def change_stamp(status: os.stat_result) -> tuple[int, ...]:
    """Values of *status* that change whenever the content of the file does.

    The modification date and the size, which a program can keep unchanged
    (exiftool -P, or PBRenamer giving a rotated image its dates back); on
    POSIX systems also the status change date, which every write updates and
    nothing can set back.  On Windows ``st_ctime`` is the creation date: it
    is left out.
    """
    stamp: tuple[int, ...] = (status.st_mtime_ns, status.st_size)
    if sys.platform != "win32":
        stamp += (status.st_ctime_ns,)
    return stamp


def same_file_path(a: str, b: str, directory: str) -> bool:
    """Return True if *a* and *b* refer to the same filesystem entry.

    Takes case sensitivity of the filesystem at *directory* into account.
    """
    if is_case_sensitive(directory):
        return a == b
    return a.lower() == b.lower()


def conflict_key(path: str, directory: str) -> str:
    """Return a normalised key for *path* suitable for conflict detection.

    On case-insensitive filesystems the key is lowercased so that
    ``File.txt`` and ``file.txt`` collide as expected.
    """
    return path if is_case_sensitive(directory) else path.lower()


# Windows error code raised by a rename between two volumes.
_ERROR_NOT_SAME_DEVICE = 17


def is_cross_device(exc: OSError) -> bool:
    """Return True if *exc* is a rename refused between two filesystems."""
    if getattr(exc, "winerror", None) == _ERROR_NOT_SAME_DEVICE:
        return True
    return exc.errno == errno.EXDEV
