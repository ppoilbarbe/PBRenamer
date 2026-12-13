"""Tests for ListFollower: windows kept in step with the file list."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from pbrenamer.ui.list_follower import ListFollower


class _Files(QObject):
    selection_changed = Signal()
    directory_loaded = Signal()
    files_reloaded = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.directory_changed = False


class _Window:
    def __init__(self, visible: bool) -> None:
        self.visible = visible

    def isVisible(self) -> bool:  # noqa: N802
        return self.visible


def _follower(files, window):
    calls: list[str] = []
    follower = ListFollower(
        files,
        lambda: window,
        on_selection=lambda: calls.append("selection"),
        on_directory=lambda: calls.append("directory"),
        on_reload=lambda: calls.append("reload"),
    )
    return follower, calls


def test_visible_window_follows_every_signal(qtbot):
    files = _Files()
    _f, calls = _follower(files, _Window(visible=True))
    files.selection_changed.emit()
    files.files_reloaded.emit()
    files.directory_changed = True
    files.files_reloaded.emit()  # another folder: left to on_directory
    files.directory_loaded.emit()
    assert calls == ["selection", "reload", "directory"]


def test_hidden_or_missing_window_is_left_alone(qtbot):
    for window in (_Window(visible=False), None):
        files = _Files()
        _f, calls = _follower(files, window)
        files.selection_changed.emit()
        files.files_reloaded.emit()
        files.directory_loaded.emit()
        assert calls == []
