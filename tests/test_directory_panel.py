"""Tests for DirectoryPanel — directory tree, its context menu and the
Shortcuts menu."""

from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest

import pbrenamer.ui.directory_panel as _dpmod
from pbrenamer.settings import get_shortcuts, set_shortcuts
from pbrenamer.ui.main_window import MainWindow


@pytest.fixture(autouse=True)
def mock_qmenu(monkeypatch):
    """Patch QMenu so that menu.exec() never blocks; exec() returns None
    (cancel) unless a test configures it."""
    mock = MagicMock()
    mock.exec.return_value = None
    monkeypatch.setattr(_dpmod, "QMenu", lambda *a, **kw: mock)
    return mock


@pytest.fixture
def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    return w


class TestNavigation:
    @pytest.mark.parametrize("current", [None, "exists"])
    def test_leave_removed_dir_noop(self, window, tmp_path, current):
        window._files.current_dir = str(tmp_path) if current else None
        window._dirs.leave_removed_dir()
        assert window._files.current_dir == (str(tmp_path) if current else None)

    def test_leave_removed_dir_nothing_exists(self, window, monkeypatch):
        window._files.current_dir = "/nonexistent/xyz"
        monkeypatch.setattr(_dpmod, "nearest_existing_dir", lambda _p: None)
        window._dirs.leave_removed_dir()
        assert window._files.current_dir == "/nonexistent/xyz"

    def test_nearest_existing_dir(self, tmp_path, monkeypatch):
        assert _dpmod.nearest_existing_dir(str(tmp_path)) == str(tmp_path)
        assert _dpmod.nearest_existing_dir(str(tmp_path / "a" / "b")) == str(tmp_path)
        monkeypatch.setattr(_dpmod.os.path, "isdir", lambda _p: False)
        assert _dpmod.nearest_existing_dir(str(tmp_path)) is None

    def test_navigate_to_nonexistent(self, window):
        window._dirs.navigate_to("/nonexistent/path/xyz")  # returns early, no crash

    def test_navigate_to_valid(self, window, tmp_path):
        window._dirs.navigate_to(str(tmp_path))  # no crash


class TestRevealCurrentDirectory:
    """The tree keeps the startup directory in view while QFileSystemModel
    loads its ancestors asynchronously."""

    @staticmethod
    def _visible(window, path: str) -> bool:
        tree = window._ui.treeDirectory
        rect = tree.visualRect(window._dirs._fs_model.index(path))
        return rect.isValid() and tree.viewport().rect().intersects(rect)

    def test_startup_dir_scrolled_into_view(self, qtbot, tmp_path):
        target = tmp_path / "a" / "b" / "c"
        target.mkdir(parents=True)
        w = MainWindow(start_dir=str(target))
        qtbot.addWidget(w)
        w.resize(900, 300)
        w.show()
        qtbot.waitUntil(lambda: self._visible(w, str(target)), timeout=5000)

    def test_rows_under_ancestor_trigger_reveal(self, window, tmp_path):
        window._dirs.navigate_to(str(tmp_path))
        window._dirs._reveal_timer.stop()
        parent = window._dirs._fs_model.index(str(tmp_path.parent))
        window._dirs._on_fs_rows_changed([parent])
        assert window._dirs._reveal_timer.isActive()

    def test_unrelated_rows_ignored(self, window, tmp_path, monkeypatch):
        target = tmp_path / "x"
        target.mkdir()
        window._dirs.navigate_to(str(target))
        window._dirs._reveal_timer.stop()
        # A sibling of the target (not an ancestor): its rows cannot move it.
        monkeypatch.setattr(window._dirs._fs_model, "filePath", lambda _i: f"{target}y")
        window._dirs._on_fs_rows_changed([object()])
        assert not window._dirs._reveal_timer.isActive()

    def test_layout_changed_without_parents_triggers_reveal(self, window, tmp_path):
        window._dirs.navigate_to(str(tmp_path))
        window._dirs._reveal_timer.stop()
        window._dirs._on_fs_rows_changed([])
        assert window._dirs._reveal_timer.isActive()

    def test_no_pending_is_noop(self, window):
        window._dirs._pending_reveal = None
        window._dirs._on_fs_rows_changed([])
        assert not window._dirs._reveal_timer.isActive()
        window._dirs._reveal_pending()  # no crash

    def test_user_interaction_cancels(self, window, tmp_path):
        window._dirs.navigate_to(str(tmp_path))
        window._ui.treeDirectory.pressed.emit(
            window._dirs._fs_model.index(str(tmp_path))
        )
        assert window._dirs._pending_reveal is None
        assert not window._dirs._reveal_timer.isActive()

    def test_selection_moved_elsewhere_drops_pending(self, window, tmp_path):
        target = tmp_path / "x"
        other = tmp_path / "y"
        target.mkdir()
        other.mkdir()
        window._dirs.navigate_to(str(target))
        window._ui.treeDirectory.setCurrentIndex(
            window._dirs._fs_model.index(str(other))
        )
        window._dirs._reveal_pending()
        assert window._dirs._pending_reveal is None


class TestOpenCurrentFolder:
    def test_opens_current_dir(self, window, tmp_path, monkeypatch):
        opened = []
        monkeypatch.setattr(_dpmod, "_open_folder", opened.append)
        window._files.current_dir = str(tmp_path)
        window._ui.actionOpenCurrentFolder.trigger()
        assert opened == [str(tmp_path)]

    @pytest.mark.parametrize("current", [None, "/nonexistent/xyz"])
    def test_no_folder_noop(self, window, monkeypatch, current):
        opened = []
        monkeypatch.setattr(_dpmod, "_open_folder", opened.append)
        window._files.current_dir = current
        window._dirs._on_open_current_folder()
        assert opened == []

    def test_shortcuts(self, window):
        keys = [k.toString() for k in window._ui.actionOpenCurrentFolder.shortcuts()]
        assert keys == ["Ctrl+Enter", "Ctrl+Return"]
        assert window._ui.actionFileOpen.shortcut().toString() == "Ctrl+O"

    def test_open_folder_uses_desktop_services(self, monkeypatch):
        urls = []
        monkeypatch.setattr(
            _dpmod.QDesktopServices, "openUrl", staticmethod(urls.append)
        )
        _dpmod._open_folder("/tmp")
        assert urls[0].toLocalFile() == "/tmp"


class TestOnDirectorySelected:
    def test_no_selection_returns_early(self, window):
        window._ui.treeDirectory.clearSelection()
        window._dirs._on_directory_selected()  # no crash

    def test_valid_dir_via_mocked_model(self, window, tmp_path, monkeypatch):
        mock_idx = MagicMock()
        mock_idx.isValid.return_value = True
        monkeypatch.setattr(
            window._ui.treeDirectory.selectionModel(),
            "selectedIndexes",
            lambda: [mock_idx],
        )
        monkeypatch.setattr(
            window._dirs._fs_model, "filePath", lambda idx: str(tmp_path)
        )
        window._dirs._on_directory_selected()
        assert window._files.current_dir == str(tmp_path)

    def test_non_directory_path_ignored(self, window, tmp_path, monkeypatch):
        f = tmp_path / "file.txt"
        f.write_text("x")
        mock_idx = MagicMock()
        monkeypatch.setattr(
            window._ui.treeDirectory.selectionModel(),
            "selectedIndexes",
            lambda: [mock_idx],
        )
        monkeypatch.setattr(window._dirs._fs_model, "filePath", lambda idx: str(f))
        prev = window._files.current_dir
        window._dirs._on_directory_selected()
        assert window._files.current_dir == prev  # unchanged


class TestShortcutsMenu:
    def test_build_shortcuts_menu_empty(self, window, monkeypatch):
        monkeypatch.setattr("pbrenamer.ui.directory_panel.system_bookmarks", lambda: [])
        window._dirs._build_shortcuts_menu()
        # Should have at least the separator + edit shortcuts action
        menu = window._ui.menuShortcuts
        assert any(a is window._ui.actionEditShortcuts for a in menu.actions())

    def test_build_shortcuts_menu_with_entries(self, window, monkeypatch):
        home = os.path.expanduser("~")
        monkeypatch.setattr("pbrenamer.ui.directory_panel.system_bookmarks", lambda: [])
        set_shortcuts([("Home", home)])
        window._dirs._build_shortcuts_menu()
        menu = window._ui.menuShortcuts
        tips = [a.statusTip() for a in menu.actions() if not a.isSeparator()]
        assert home in tips

    def test_build_shortcuts_menu_with_sys_bookmarks(self, window, monkeypatch):
        home = os.path.expanduser("~")
        monkeypatch.setattr(
            "pbrenamer.ui.directory_panel.system_bookmarks", lambda: [("Home", home)]
        )
        window._dirs._build_shortcuts_menu()
        menu = window._ui.menuShortcuts
        tips = [a.statusTip() for a in menu.actions() if not a.isSeparator()]
        assert home in tips

    def test_on_shortcut_valid_dir(self, window, tmp_path, monkeypatch):
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._dirs._on_shortcut(str(tmp_path))
        assert window._files.current_dir == str(tmp_path)
        assert called

    def test_on_shortcut_reloads_only_once(self, window, tmp_path, monkeypatch):
        # _navigate_to()'s setCurrentIndex() synchronously fires
        # selectionChanged -> _on_directory_selected(); _current_dir must
        # already equal the target path at that point so its same-path guard
        # swallows the redundant call, leaving only the explicit reload here.
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._dirs._on_shortcut(str(tmp_path))
        assert len(called) == 1

    def test_on_shortcut_nonexistent_noop(self, window):
        original = window._files.current_dir
        window._dirs._on_shortcut("/nonexistent/xyz/abc")
        assert window._files.current_dir == original

    def test_on_tree_context_menu_early_return(self, window, monkeypatch):
        # Line 1023: path is not a directory → early return before menu is shown.
        from PySide6.QtCore import QModelIndex, QPoint

        monkeypatch.setattr(
            window._ui.treeDirectory, "indexAt", lambda pos: QModelIndex()
        )
        window._files.current_dir = "/nonexistent/not_a_dir_xyz"
        window._dirs._on_tree_context_menu(QPoint(0, 0))  # early return, no menu

    def test_on_tree_context_menu_no_current_dir(self, window):
        window._files.current_dir = None
        window._dirs._on_tree_context_menu(window._ui.treeDirectory.pos())

    def test_on_tree_context_menu_shows_menu(self, window, tmp_path):
        window._files.current_dir = str(tmp_path)
        window._dirs._on_tree_context_menu(window._ui.treeDirectory.pos())

    @pytest.mark.parametrize(
        ("choice", "target"),
        [(0, "_open_folder"), (1, "_create_folder"), (2, "_add_shortcut")],
    )
    def test_on_tree_context_menu_chosen(
        self, window, tmp_path, mock_qmenu, monkeypatch, choice, target
    ):
        """Open, Create folder… and Add as shortcut…, in this order."""
        actions = [MagicMock(), MagicMock(), MagicMock()]
        mock_qmenu.addAction.side_effect = actions
        mock_qmenu.exec.return_value = actions[choice]
        from PySide6.QtCore import QModelIndex

        monkeypatch.setattr(
            window._ui.treeDirectory, "indexAt", lambda pos: QModelIndex()
        )
        window._files.current_dir = str(tmp_path)
        called = []
        if target == "_open_folder":
            monkeypatch.setattr(_dpmod, target, called.append)
        else:
            monkeypatch.setattr(window._dirs, target, called.append)
        window._dirs._on_tree_context_menu(window._ui.treeDirectory.pos())
        assert called == [str(tmp_path)]
        open_text = mock_qmenu.addAction.call_args_list[0].args[1]
        assert open_text.endswith("\tCtrl+Enter")

    def _ask_name(self, monkeypatch, name, ok=True):
        monkeypatch.setattr(
            _dpmod.QInputDialog, "getText", staticmethod(lambda *a, **k: (name, ok))
        )

    def _warnings(self, monkeypatch):
        shown = []
        monkeypatch.setattr(
            _dpmod.QMessageBox,
            "warning",
            staticmethod(lambda *a, **k: shown.append(a[2])),
        )
        return shown

    def test_create_folder(self, window, tmp_path, monkeypatch):
        self._ask_name(monkeypatch, "  New one ")
        shown = self._warnings(monkeypatch)
        window._dirs._create_folder(str(tmp_path))
        assert (tmp_path / "New one").is_dir()
        assert shown == []
        assert "New one" in window.statusBar().currentMessage()

    @pytest.mark.parametrize(("name", "ok"), [("x", False), ("   ", True)])
    def test_create_folder_cancelled(self, window, tmp_path, monkeypatch, name, ok):
        self._ask_name(monkeypatch, name, ok)
        window._dirs._create_folder(str(tmp_path))
        assert list(tmp_path.iterdir()) == []

    @pytest.mark.parametrize("name", [".", "..", "a/b"])
    def test_create_folder_invalid(self, window, tmp_path, monkeypatch, name):
        self._ask_name(monkeypatch, name)
        shown = self._warnings(monkeypatch)
        window._dirs._create_folder(str(tmp_path))
        assert "Invalid folder name" in shown[0]
        assert list(tmp_path.iterdir()) == []

    def test_create_folder_exists(self, window, tmp_path, monkeypatch):
        (tmp_path / "dup").mkdir()
        self._ask_name(monkeypatch, "dup")
        shown = self._warnings(monkeypatch)
        window._dirs._create_folder(str(tmp_path))
        assert shown == ["“dup” already exists."]

    def test_create_folder_os_error(self, window, tmp_path, monkeypatch):
        self._ask_name(monkeypatch, "x")
        shown = self._warnings(monkeypatch)
        window._dirs._create_folder(str(tmp_path / "missing"))
        assert len(shown) == 1
        assert not (tmp_path / "missing").exists()

    @staticmethod
    def _shortcut_name(monkeypatch, answer, ok=True):
        """Answer the shortcut name dialog; return the names it proposed."""
        proposed = []

        def get_text(parent, title, label, text=""):
            proposed.append(text)
            return answer if answer is not None else text, ok

        monkeypatch.setattr(
            "pbrenamer.ui.shortcuts_dialog.QInputDialog.getText", get_text
        )
        return proposed

    def test_add_shortcut_proposes_folder_name(self, window, tmp_path, monkeypatch):
        proposed = self._shortcut_name(monkeypatch, None)
        window._dirs._add_shortcut(str(tmp_path))
        assert proposed == [tmp_path.name]
        assert (tmp_path.name, str(tmp_path)) in get_shortcuts()

    def test_add_shortcut_renamed(self, window, tmp_path, monkeypatch):
        self._shortcut_name(monkeypatch, "  Photos  ")
        window._dirs._add_shortcut(str(tmp_path))
        assert ("Photos", str(tmp_path)) in get_shortcuts()

    @pytest.mark.parametrize(("answer", "ok"), [("X", False), ("  ", True)])
    def test_add_shortcut_cancelled_or_empty(
        self, window, tmp_path, monkeypatch, answer, ok
    ):
        self._shortcut_name(monkeypatch, answer, ok)
        window._dirs._add_shortcut(str(tmp_path))
        assert get_shortcuts() == []

    def test_add_shortcut_duplicate_not_asked(self, window, tmp_path, monkeypatch):
        proposed = self._shortcut_name(monkeypatch, None)
        window._dirs._add_shortcut(str(tmp_path))
        window._dirs._add_shortcut(str(tmp_path))
        assert len(proposed) == 1
        assert sum(1 for _, p in get_shortcuts() if p == str(tmp_path)) == 1

    def test_add_shortcut_root_proposes_path(self, window, monkeypatch):
        # os.path.basename("/") = "" → the path itself is proposed
        proposed = self._shortcut_name(monkeypatch, None)
        window._dirs._add_shortcut("/")
        assert proposed == ["/"]

    def test_on_edit_shortcuts(self, window, monkeypatch):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        monkeypatch.setattr(ShortcutsDialog, "exec", lambda self: 0)
        window._dirs._on_edit_shortcuts()
