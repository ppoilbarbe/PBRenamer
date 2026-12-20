"""Redate files: evenly spaced modification dates, in a given order, or the
capture date of each image, read from its metadata.

Dates are integers, in nanoseconds since the epoch (``st_mtime_ns``): a float
would lose the last digits.
"""

from __future__ import annotations

import enum
import logging
import os
from collections.abc import Callable, Iterable, Mapping, Sequence

from pbrenamer.core import capture_date
from pbrenamer.core.capture_date import DateSource

_log = logging.getLogger(__name__)

NS_PER_SECOND = 10**9
MIN_STEP_NS = NS_PER_SECOND
# 9999-12-31 00:00 UTC: past it, some time zones reach the year 10000, which
# date widgets cannot show.
MAX_DATE_NS = 253_402_214_400 * NS_PER_SECOND


class RedateProblem(enum.Enum):
    """Why files cannot be redated as asked."""

    START_NOT_BEFORE_END = enum.auto()
    STEP_TOO_SHORT = enum.auto()
    OUT_OF_RANGE = enum.auto()


def mtimes(paths: Iterable[str]) -> tuple[int, int] | None:
    """Earliest and latest modification dates of *paths*, unreadable files
    skipped; None when no file can be read."""
    dates: list[int] = []
    for path in paths:
        try:
            dates.append(os.stat(path).st_mtime_ns)
        except OSError as exc:
            _log.debug("No modification date for %s: %s", path, exc)
    return (min(dates), max(dates)) if dates else None


def _last_date(
    count: int, start_ns: int, end_ns: int | None, step_ns: int | None
) -> int:
    if (end_ns is None) == (step_ns is None):
        raise ValueError("either an end date or a step is needed")
    if count < 1:
        raise ValueError("at least 1 file is needed")
    if count == 1:
        return start_ns
    return end_ns if end_ns is not None else start_ns + (count - 1) * step_ns


def check(
    count: int,
    start_ns: int,
    end_ns: int | None = None,
    step_ns: int | None = None,
) -> RedateProblem | None:
    """Return what prevents redating *count* files from *start_ns*, either to
    *end_ns* or every *step_ns*; None when nothing does.

    A single file gets the start date: the end date or step is ignored.
    """
    last = _last_date(count, start_ns, end_ns, step_ns)
    if count > 1 and end_ns is not None and start_ns >= end_ns:
        return RedateProblem.START_NOT_BEFORE_END
    if last - start_ns < (count - 1) * MIN_STEP_NS:
        return RedateProblem.STEP_TOO_SHORT
    if last > MAX_DATE_NS:
        return RedateProblem.OUT_OF_RANGE
    return None


def compute_dates(
    count: int,
    start_ns: int,
    end_ns: int | None = None,
    step_ns: int | None = None,
) -> list[int]:
    """The *count* dates, evenly spaced from *start_ns*, either to *end_ns*
    (reached exactly by the last one) or every *step_ns*.  A single file gets
    *start_ns*."""
    if count == 1:
        _last_date(count, start_ns, end_ns, step_ns)
        return [start_ns]
    span = _last_date(count, start_ns, end_ns, step_ns) - start_ns
    return [start_ns + i * span // (count - 1) for i in range(count)]


def metadata_dates(
    paths: Sequence[str],
    base_of: Callable[[str], str],
    sidecars: Mapping[str, Sequence[str]],
    step: Callable[[], bool] | None = None,
) -> dict[DateSource, list[int | None]] | None:
    """Capture dates of *paths*, for each source, None where there is none.

    A sidecar gets the dates of its base file (``base_of``); *sidecars* maps
    each base file to its sidecars.  *step* is called before each base file
    read: when it returns False, the reading stops and None is returned.
    """
    by_base: dict[str, dict[DateSource, int | None]] = {}
    for path in paths:
        base = base_of(path)
        if base in by_base:
            continue
        if step is not None and not step():
            return None
        by_base[base] = capture_date.capture_dates(base, sidecars.get(base, ()))
    return {
        source: [by_base[base_of(path)][source] for path in paths]
        for source in DateSource
    }


def set_mtime(path: str, mtime_ns: int) -> int:
    """Set the modification date of *path*, keeping its access date; return
    the previous modification date."""
    status = os.stat(path)
    os.utime(path, ns=(status.st_atime_ns, mtime_ns))
    return status.st_mtime_ns


def apply_dates(
    paths: list[str], dates: Sequence[int | None]
) -> tuple[list[tuple[str, int]], list[str]]:
    """Give each path its date, going on after a failure; a path whose date
    is None is left unchanged.

    Return the files done, as (path, previous date), and the error messages.
    """
    done: list[tuple[str, int]] = []
    errors: list[str] = []
    for path, date in zip(paths, dates, strict=True):
        if date is None:
            continue
        try:
            done.append((path, set_mtime(path, date)))
        except (OSError, OverflowError) as exc:
            errors.append(f"{os.path.basename(path)}: {exc}")
    _log.info("Redated %d file(s), %d error(s)", len(done), len(errors))
    return done, errors
