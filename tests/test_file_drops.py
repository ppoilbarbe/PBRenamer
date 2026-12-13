"""Tests for FileDrops — files moved or copied by drag and drop."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow, QMessageBox

from pbrenamer import profiles
from pbrenamer.core.undo import UndoManager
from pbrenamer.ui.file_drops import FileDrops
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
    undo = UndoManager()
    drops = FileDrops(ui, ctrl, undo, win)
    yield ctrl, ui, drops, undo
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


def _all(ui):
    root = ui.tblFiles.invisibleRootItem()
    return [root.child(i) for i in range(root.childCount())]


def _item(ui, name):
    for item in _all(ui):
        if item.data(0, Qt.ItemDataRole.UserRole).endswith("/" + name):
            return item
    raise KeyError(name)


def _names(ui):
    return [
        item.data(0, Qt.ItemDataRole.UserRole).rsplit("/", 1)[-1] for item in _all(ui)
    ]


class TestDropWithSidecars:
    @pytest.fixture
    def dirs(self, tmp_path):
        src, dst = tmp_path / "src", tmp_path / "dst"
        src.mkdir()
        dst.mkdir()
        _photos(src)
        return src, dst

    @pytest.fixture(autouse=True)
    def _sidecar_mode(self, files):
        files[1].chkSidecarMode.setChecked(True)

    def test_listed_file_takes_its_sidecars(self, files, dirs):
        ctrl, ui, drops, undo = files
        src, dst = dirs
        _display(ctrl, sidecar_column=True)
        ctrl.set_directory(str(src))
        drops.drop_files([str(src / "a.jpg")], str(dst), True)
        assert sorted(p.name for p in dst.iterdir()) == ["a.info", "a.jpg", "a.xmp"]
        assert "a.xmp" not in _names(ui)
        assert ui.tblFiles.currentItem().text(0) == "b.jpg"

    def test_external_file_takes_its_sidecars(self, files, dirs, tmp_path):
        ctrl, _ui, drops, undo = files
        src, dst = dirs
        ctrl.set_directory(str(dst))
        drops.drop_files([str(src / "c.jpg")], str(dst), False)
        assert sorted(p.name for p in dst.iterdir()) == ["c.jpg", "c.xmp"]
        assert (src / "c.xmp").exists()

    def test_sidecar_dropped_with_base_not_duplicated(self, files, dirs):
        ctrl, _ui, drops, undo = files
        src, dst = dirs
        ctrl.set_directory(str(src))
        drops.drop_files([str(src / "c.xmp"), str(src / "c.jpg")], str(dst), True)
        assert sorted(p.name for p in dst.iterdir()) == ["c.jpg", "c.xmp"]
        assert len(undo) == 1

    def test_skip_drops_whole_unit(self, files, dirs, monkeypatch):
        ctrl, _ui, drops, undo = files
        src, dst = dirs
        (dst / "a.xmp").write_text("old")
        ctrl.set_directory(str(src))

        def fake_exec(box):
            box._clicked = [
                b for b in box.buttons() if box.buttonRole(b) == QMessageBox.NoRole
            ][0]

        monkeypatch.setattr(QMessageBox, "exec", fake_exec)
        monkeypatch.setattr(QMessageBox, "clickedButton", lambda box: box._clicked)
        drops.drop_files([str(src / "a.jpg"), str(src / "b.jpg")], str(dst), True)
        assert sorted(p.name for p in dst.iterdir()) == ["a.xmp", "b.jpg"]
        assert (dst / "a.xmp").read_text() == "old"
        assert (src / "a.jpg").exists()

    def test_overwritten_copy_not_undoable(self, files, dirs, monkeypatch):
        ctrl, _ui, drops, undo = files
        src, dst = dirs
        (dst / "b.jpg").write_text("old")
        ctrl.set_directory(str(src))

        def fake_exec(box):
            box._clicked = [
                b for b in box.buttons() if box.buttonRole(b) == QMessageBox.YesRole
            ][0]

        monkeypatch.setattr(QMessageBox, "exec", fake_exec)
        monkeypatch.setattr(QMessageBox, "clickedButton", lambda box: box._clicked)
        drops.drop_files([str(src / "b.jpg"), str(src / "n.txt")], str(dst), False)
        assert (dst / "b.jpg").read_text() == "x"
        entry = undo._history[-1]
        assert entry.pairs == [(str(src / "n.txt"), str(dst / "n.txt"))]

    def test_sidecars_of_feeds_drag(self, files, dirs):
        ctrl, ui, drops, undo = files
        src, _dst = dirs
        _display(ctrl, sidecar_column=True)
        ctrl.set_directory(str(src))
        mime = ui.tblFiles.mimeData([_item(ui, "a.jpg"), _item(ui, "a.xmp")])
        assert sorted(u.toLocalFile() for u in mime.urls()) == [
            str(src / "a.info"),
            str(src / "a.jpg"),
            str(src / "a.xmp"),
        ]


class TestDropWithoutSidecarMode:
    """Outside sidecar mode, sidecars are independent files: neither a drag
    nor a drop takes them along."""

    @pytest.fixture
    def dirs(self, tmp_path):
        src, dst = tmp_path / "src", tmp_path / "dst"
        src.mkdir()
        dst.mkdir()
        _photos(src)
        return src, dst

    def test_listed_file_moves_alone(self, files, dirs):
        ctrl, ui, drops, undo = files
        src, dst = dirs
        _display(ctrl, sidecar_column=True)
        ctrl.set_directory(str(src))
        drops.drop_files([str(src / "a.jpg")], str(dst), True)
        assert [p.name for p in dst.iterdir()] == ["a.jpg"]
        assert (src / "a.xmp").exists()
        assert (src / "a.info").exists()

    def test_external_file_copied_alone(self, files, dirs):
        ctrl, _ui, drops, undo = files
        src, dst = dirs
        ctrl.set_directory(str(dst))
        drops.drop_files([str(src / "c.jpg")], str(dst), False)
        assert [p.name for p in dst.iterdir()] == ["c.jpg"]

    def test_sidecar_dropped_with_base_moved_once(self, files, dirs):
        ctrl, _ui, drops, undo = files
        src, dst = dirs
        ctrl.set_directory(str(src))
        drops.drop_files([str(src / "c.xmp"), str(src / "c.jpg")], str(dst), True)
        assert sorted(p.name for p in dst.iterdir()) == ["c.jpg", "c.xmp"]

    def test_drag_carries_only_selected_files(self, files, dirs):
        ctrl, ui, drops, undo = files
        src, _dst = dirs
        _display(ctrl, sidecar_column=True)
        ctrl.set_directory(str(src))
        mime = ui.tblFiles.mimeData([_item(ui, "a.jpg")])
        assert [u.toLocalFile() for u in mime.urls()] == [str(src / "a.jpg")]
