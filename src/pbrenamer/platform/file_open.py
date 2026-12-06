"""Receive the files and folders the system asks the application to open.

On macOS, the Finder ("Open With", a drop on the Dock icon) does not pass
the path on the command line: it sends an "open documents" event, which Qt
delivers to the application as a ``QFileOpenEvent`` — at launch, and also
while the application is running, since macOS keeps a single instance.

``FileOpenReceiver`` catches these events from the moment the application
exists, keeps the paths received before the main window is ready (the
startup profile dialog may run first), then hands each path to the handler
given to ``attach``.  Other platforms never send such events: installing
the receiver there is harmless.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QFileOpenEvent

_log = logging.getLogger(__name__)


class FileOpenReceiver(QObject):
    """Event filter on the application for ``QEvent.FileOpen``."""

    def __init__(self, app: QObject) -> None:
        super().__init__(app)
        self._handler: Callable[[str], None] | None = None
        self._pending: list[str] = []
        app.installEventFilter(self)

    def attach(self, handler: Callable[[str], None]) -> None:
        """Send every path received so far, then each new one, to *handler*."""
        self._handler = handler
        pending, self._pending = self._pending, []
        for path in pending:
            handler(path)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if event.type() != QEvent.Type.FileOpen:
            return False
        assert isinstance(event, QFileOpenEvent)
        path = event.file() or event.url().toLocalFile()
        if not path:
            return False
        _log.info("Open requested by the system: %s", path)
        if self._handler is None:
            self._pending.append(path)
        else:
            self._handler(path)
        return True
