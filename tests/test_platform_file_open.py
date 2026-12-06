"""Tests for pbrenamer.platform.file_open — system "open documents" events."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QUrl
from PySide6.QtGui import QFileOpenEvent

from pbrenamer.platform.file_open import FileOpenReceiver


@pytest.fixture
def receiver(qapp):
    rec = FileOpenReceiver(qapp)
    yield rec
    qapp.removeEventFilter(rec)
    rec.setParent(None)


def _send(qapp, path: str) -> bool:
    return QCoreApplication.sendEvent(qapp, QFileOpenEvent(path))


class TestFileOpenReceiver:
    def test_paths_before_attach_are_kept_then_delivered(self, qapp, receiver):
        _send(qapp, "/a")
        _send(qapp, "/b")
        received: list[str] = []
        receiver.attach(received.append)
        assert received == ["/a", "/b"]

    def test_paths_after_attach_are_delivered_at_once(self, qapp, receiver):
        received: list[str] = []
        receiver.attach(received.append)
        _send(qapp, "/c")
        assert received == ["/c"]

    def test_pending_paths_are_delivered_once(self, qapp, receiver):
        _send(qapp, "/a")
        first: list[str] = []
        receiver.attach(first.append)
        second: list[str] = []
        receiver.attach(second.append)
        assert first == ["/a"]
        assert second == []

    def test_file_url_is_accepted(self, qapp, receiver):
        received: list[str] = []
        receiver.attach(received.append)
        event = QFileOpenEvent(QUrl.fromLocalFile("/d/e.txt"))
        QCoreApplication.sendEvent(qapp, event)
        assert received == ["/d/e.txt"]

    def test_other_events_are_ignored(self, qapp, receiver):
        received: list[str] = []
        receiver.attach(received.append)
        assert receiver.eventFilter(qapp, QEvent(QEvent.Type.User)) is False
        assert received == []
