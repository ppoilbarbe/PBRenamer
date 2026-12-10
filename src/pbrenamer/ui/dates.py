"""Display of file dates: ISO order, local time, down to the millisecond."""

from __future__ import annotations

from PySide6.QtCore import QDateTime

DATE_FORMAT = "yyyy-MM-dd HH:mm:ss.zzz"
NS_PER_MS = 10**6


def to_qdatetime(date_ns: int) -> QDateTime:
    """Local date of *date_ns*, in nanoseconds since the epoch."""
    return QDateTime.fromMSecsSinceEpoch(date_ns // NS_PER_MS)


def date_text(date_ns: int) -> str:
    return to_qdatetime(date_ns).toString(DATE_FORMAT)
