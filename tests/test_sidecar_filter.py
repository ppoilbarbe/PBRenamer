"""Tests for SidecarFilter — filter on the content of the sidecars."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow

from pbrenamer import profiles
from pbrenamer.ui.file_list import FileListController
from pbrenamer.ui.main_window_ui import Ui_MainWindow
from pbrenamer.ui.window_state import WindowState


@pytest.fixture
def files(qtbot):
    win = QMainWindow()
    qtbot.addWidget(win)
    ui = Ui_MainWindow()
    ui.setupUi(win)
    ctrl = FileListController(ui, WindowState(), win)
    yield ctrl, ui
    win.close()


def _display(ctrl, **values):
    data = profiles.load()
    data["display"].update(values)
    profiles.save(data)
    ctrl.apply_display()


def _photos(tmp_path):
    for name in ("a.jpg", "a.xmp", "a.info", "b.jpg", "c.jpg", "c.xmp", "n.txt"):
        (tmp_path / name).write_text("x")
    (tmp_path / "a.xmp").write_text("<subject>Paris</subject>")
    (tmp_path / "c.xmp").write_text("<subject>Lyon</subject>")
    return tmp_path


def _paths(ui):
    root = ui.tblFiles.invisibleRootItem()
    return [
        root.child(i).data(0, Qt.ItemDataRole.UserRole)
        for i in range(root.childCount())
    ]


def _names(ui):
    return [p.rsplit("/", 1)[-1] for p in _paths(ui)]


class TestContentFilter:
    @pytest.fixture
    def shown(self, files, tmp_path):
        ctrl, ui = files
        _photos(tmp_path)
        _display(ctrl, sidecar_filter=True)
        ctrl.set_directory(str(tmp_path))
        return ctrl, ui

    def test_debounced_filter(self, shown, qtbot):
        ctrl, ui = shown
        ui.cmbSidecarFilter.setEditText("PARIS")
        assert ctrl._filter.pending
        qtbot.waitUntil(lambda: len(_paths(ui)) == 3, timeout=2000)
        assert _names(ui) == ["a.info", "a.jpg", "a.xmp"]

    def test_invalid_pattern_marked(self, shown):
        ctrl, ui = shown
        ui.cmbSidecarFilter.setEditText("(")
        assert "red" in ui.cmbSidecarFilter.lineEdit().styleSheet()
        assert not ctrl._filter.pending
        ctrl._filter.apply_pattern()
        assert len(_paths(ui)) == 7
        ui.cmbSidecarFilter.setEditText("(a)")
        assert ui.cmbSidecarFilter.lineEdit().styleSheet() == ""

    def test_unchanged_pattern_no_reload(self, shown, qtbot):
        ctrl, ui = shown
        ui.cmbSidecarFilter.setEditText("lyon")
        ctrl._filter.apply_pattern()
        with qtbot.assertNotEmitted(ctrl.files_reloaded):
            ctrl._filter.apply_pattern()

    def test_cleared_shows_all(self, shown):
        ctrl, ui = shown
        ui.cmbSidecarFilter.setEditText("lyon")
        ctrl._filter.apply_pattern()
        assert _names(ui) == ["c.jpg", "c.xmp"]
        ui.cmbSidecarFilter.setEditText("")
        ctrl._filter.apply_pattern()
        assert len(_paths(ui)) == 7

    def test_return_records_history(self, shown):
        ctrl, ui = shown
        profiles.set_history("sidecar_filter", ["lyon", "paris"])
        data = profiles.load()
        data["display"]["history_max"] = 2
        profiles.save(data)
        ui.cmbSidecarFilter.setEditText("subject")
        ui.cmbSidecarFilter.lineEdit().returnPressed.emit()
        assert profiles.get_history("sidecar_filter") == ["subject", "lyon"]
        combo = ui.cmbSidecarFilter
        assert [combo.itemText(i) for i in range(combo.count())] == [
            "subject",
            "lyon",
        ]
        assert combo.currentText() == "subject"

    def test_return_ignores_empty_and_invalid(self, shown):
        ctrl, ui = shown
        ui.cmbSidecarFilter.setEditText("(")
        ui.cmbSidecarFilter.lineEdit().returnPressed.emit()
        ui.cmbSidecarFilter.setEditText("")
        ui.cmbSidecarFilter.lineEdit().returnPressed.emit()
        assert profiles.get_history("sidecar_filter") == []

    def test_cleared_on_directory_change(self, shown, tmp_path):
        ctrl, ui = shown
        ui.cmbSidecarFilter.setEditText("lyon")
        ctrl._filter.apply_pattern()
        other = tmp_path / "sub"
        other.mkdir()
        (other / "x.jpg").write_text("x")
        ctrl.set_directory(str(other))
        assert ui.cmbSidecarFilter.currentText() == ""
        assert _names(ui) == ["x.jpg"]
