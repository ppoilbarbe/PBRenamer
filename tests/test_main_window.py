"""Tests for MainWindow — full business logic coverage."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QPainter,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QMessageBox,
    QStyleOptionViewItem,
)

import pbrenamer.core.planner as _planmod
import pbrenamer.ui.file_list as _flmod
import pbrenamer.ui.main_window as _mwmod
from pbrenamer.core import replacement as _repl
from pbrenamer.settings import (
    get_last_dir,
    get_shortcuts,
    get_toolbar_state,
    set_extension_normalization,
    set_last_dir,
    set_restore_last_dir,
    set_restore_toolbar_state,
    set_shortcuts,
    set_sidecar_suffixes,
    set_toolbar_state,
)
from pbrenamer.ui.main_window import MainWindow
from pbrenamer.ui.rule_panel_pattern import _SearchModeDelegate

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def mock_qmenu(monkeypatch):
    """Patch QMenu in main_window and file_list so menu.exec() never blocks in any test.

    By default exec() returns None (cancel).  Tests that need a specific return
    value can configure the mock, e.g. to simulate choosing the first action:
        mock_qmenu.exec.return_value = mock_qmenu.addAction.return_value
    """
    mock = MagicMock()
    mock.exec.return_value = None
    monkeypatch.setattr(_mwmod, "QMenu", lambda *a, **kw: mock)
    monkeypatch.setattr(_flmod, "QMenu", lambda *a, **kw: mock)
    return mock


@pytest.fixture
def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    return w


def _find_item(window, full_path: str):
    """Return the QTreeWidgetItem whose UserRole data matches full_path."""
    root = window._ui.tblFiles.invisibleRootItem()
    for i in range(root.childCount()):
        item = root.child(i)
        if item.data(0, Qt.ItemDataRole.UserRole) == full_path:
            return item
    return None


# ---------------------------------------------------------------------------
# _SearchModeDelegate.paint  (lines 56-73)
# ---------------------------------------------------------------------------


class TestSearchModeDelegate:
    def test_paint_all_modes(self, qtbot):
        from PySide6.QtWidgets import QComboBox

        combo = QComboBox()
        qtbot.addWidget(combo)
        delegate = _SearchModeDelegate(combo)

        model = QStandardItemModel()
        for text, mode in [
            ("^foo$", "regex"),
            ("hello world", "plain"),
            ("{L}", "pattern"),
            ("unlabelled", "other"),  # unknown mode → empty label → early return
        ]:
            item = QStandardItem(text)
            item.setData(mode, Qt.ItemDataRole.UserRole)
            model.appendRow(item)

        px = QPixmap(300, 24)
        painter = QPainter(px)
        opt = QStyleOptionViewItem()
        opt.rect = px.rect()
        opt.palette = QApplication.palette()

        for row in range(model.rowCount()):
            idx = model.index(row, 0)
            delegate.paint(painter, opt, idx)

        painter.end()


# ---------------------------------------------------------------------------
# __init__ branches  (lines 112, 114, 116, 118)
# ---------------------------------------------------------------------------


class TestInit:
    def test_with_start_dir(self, qtbot, tmp_path):
        w = MainWindow(start_dir=str(tmp_path))
        qtbot.addWidget(w)
        # No crash; _startup_navigate will run after singleShot fires

    def test_start_file_is_selected(self, qtbot, tmp_path):
        a = tmp_path / "a.txt"
        b = tmp_path / "b.txt"
        a.touch()
        b.touch()
        w = MainWindow(start_dir=str(tmp_path), start_file=str(b))
        qtbot.addWidget(w)
        w.show()
        qtbot.waitExposed(w)
        qtbot.waitUntil(lambda: w._files.selected_paths() == [str(b)])
        # The list gets the focus, so the selection is not shown greyed.
        assert w.focusWidget() is w._ui.tblFiles

    def test_unlisted_start_file_selects_nothing(self, qtbot, tmp_path):
        (tmp_path / "a.txt").touch()
        hidden = tmp_path / "b.jpg"
        hidden.touch()
        w = MainWindow(start_dir=str(tmp_path))
        qtbot.addWidget(w)
        w._ui.edtFilter.setText("*.txt")
        w._files.set_directory(str(tmp_path))
        w._select_start_file(str(hidden))
        assert w._files.selected_paths() == []
        assert "b.jpg" in w.statusBar().currentMessage()

    def test_open_path_file_selects_it_in_its_folder(self, window, qtbot, tmp_path):
        # macOS Finder "Open With" / Dock drop, while the window is open.
        other = tmp_path / "other"
        other.mkdir()
        folder = tmp_path / "photos"
        folder.mkdir()
        (folder / "a.jpg").touch()
        b = folder / "b.jpg"
        b.touch()
        window._files.set_directory(str(other))
        window.open_path(str(b))
        qtbot.waitUntil(lambda: window._files.selected_paths() == [str(b)])
        assert window._files.current_dir == str(folder)

    def test_open_path_folder_shows_it(self, window, qtbot, tmp_path):
        window.open_path(str(tmp_path))
        qtbot.waitUntil(lambda: window._files.current_dir == str(tmp_path))
        assert window._files.selected_paths() == []

    def test_open_path_at_launch_wins_over_startup_dir(self, qtbot, tmp_path):
        # The open event arrives right after launch: the startup navigation
        # queued by __init__ must not take the window back to its own dir.
        start = tmp_path / "start"
        start.mkdir()
        target = tmp_path / "target"
        target.mkdir()
        f = target / "f.txt"
        f.touch()
        w = MainWindow(start_dir=str(start))
        qtbot.addWidget(w)
        w.open_path(str(f))
        qtbot.waitUntil(lambda: w._files.selected_paths() == [str(f)])
        qtbot.wait(50)
        assert w._files.current_dir == str(target)

    def test_restore_last_dir_branch(self, qtbot, tmp_path):
        set_restore_last_dir(True)
        set_last_dir(str(tmp_path))
        w = MainWindow()
        qtbot.addWidget(w)

    def test_else_branch(self, qtbot):
        # Neither start_dir nor restore_last_dir → os.getcwd()
        set_restore_last_dir(False)
        w = MainWindow()
        qtbot.addWidget(w)

    def test_restore_toolbar_state_branch(self, qtbot):
        set_restore_toolbar_state(True)
        set_toolbar_state(
            {
                "mode": 0,
                "recursive": False,
                "keep_extension": True,
                "auto_preview": False,
                "filter": "",
            }
        )
        w = MainWindow()
        qtbot.addWidget(w)


# ---------------------------------------------------------------------------
# _startup_navigate / _navigate_to  (lines 132-149)
# ---------------------------------------------------------------------------


class TestNavigation:
    def test_startup_navigate_loads_new_dir(self, window, tmp_path):
        window._files.current_dir = None
        window._startup_navigate(str(tmp_path))
        assert window._files.current_dir == str(tmp_path)

    def test_startup_navigate_same_dir_no_extra_reload(self, window, tmp_path):
        # When _current_dir == path, the explicit reload branch (lines 140-141)
        # is not taken (the signal path may still fire from _navigate_to).
        window._files.current_dir = str(tmp_path)
        window._startup_navigate(str(tmp_path))
        assert window._files.current_dir == str(tmp_path)

    def test_startup_navigate_reload_branch(self, window, tmp_path, monkeypatch):
        # Lines 140-141: explicit reload when QFileSystemModel hasn't loaded the
        # index yet (lazy load); simulate by making _navigate_to a no-op so the
        # selectionChanged signal never fires and _current_dir is not updated.
        window._files.current_dir = None
        monkeypatch.setattr(window, "_navigate_to", lambda path: None)
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._startup_navigate(str(tmp_path))
        assert window._files.current_dir == str(tmp_path)
        assert called

    def test_startup_navigate_missing_goes_to_parent(self, window, tmp_path):
        window._files.current_dir = None
        window._startup_navigate(str(tmp_path / "gone" / "deeper"))
        assert window._files.current_dir == str(tmp_path)
        message = window.statusBar().currentMessage()
        assert str(tmp_path / "gone" / "deeper") in message
        assert "does not exist" in message

    def test_missing_start_path_reported_after_startup(self, qtbot, tmp_path):
        # Full startup: the message must survive the listing of the folder.
        (tmp_path / "a.txt").touch()
        missing = tmp_path / "nope.txt"
        w = MainWindow(start_dir=str(missing))
        qtbot.addWidget(w)
        w.show()
        qtbot.waitExposed(w)
        qtbot.waitUntil(lambda: w._files.current_dir == str(tmp_path))
        qtbot.wait(200)
        assert str(missing) in w.statusBar().currentMessage()

    def test_existing_start_dir_shows_no_missing_message(self, window, tmp_path):
        window._files.current_dir = None
        window._startup_navigate(str(tmp_path))
        assert str(tmp_path) in window.statusBar().currentMessage()
        assert "“" not in window.statusBar().currentMessage()

    def test_startup_navigate_missing_file_path(self, window, tmp_path):
        # A path that is now a file: its folder is shown.
        (tmp_path / "f.txt").write_text("x")
        window._files.current_dir = None
        window._startup_navigate(str(tmp_path / "f.txt"))
        assert window._files.current_dir == str(tmp_path)

    def test_startup_navigate_nothing_exists(self, window, monkeypatch):
        # Not even the root (a removed drive): nothing is loaded.
        window._files.current_dir = None
        monkeypatch.setattr(_mwmod, "_nearest_existing_dir", lambda _p: None)
        window._startup_navigate("/nonexistent/path/xyz")
        assert window._files.current_dir is None

    def test_nearest_existing_dir(self, tmp_path, monkeypatch):
        assert _mwmod._nearest_existing_dir(str(tmp_path)) == str(tmp_path)
        assert _mwmod._nearest_existing_dir(str(tmp_path / "a" / "b")) == str(tmp_path)
        monkeypatch.setattr(_mwmod.os.path, "isdir", lambda _p: False)
        assert _mwmod._nearest_existing_dir(str(tmp_path)) is None

    def test_navigate_to_nonexistent(self, window):
        window._navigate_to("/nonexistent/path/xyz")  # returns early, no crash

    def test_navigate_to_valid(self, window, tmp_path):
        window._navigate_to(str(tmp_path))  # no crash


class TestRevealCurrentDirectory:
    """The tree keeps the startup directory in view while QFileSystemModel
    loads its ancestors asynchronously."""

    @staticmethod
    def _visible(window, path: str) -> bool:
        tree = window._ui.treeDirectory
        rect = tree.visualRect(window._fs_model.index(path))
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
        window._navigate_to(str(tmp_path))
        window._reveal_timer.stop()
        parent = window._fs_model.index(str(tmp_path.parent))
        window._on_fs_rows_changed([parent])
        assert window._reveal_timer.isActive()

    def test_unrelated_rows_ignored(self, window, tmp_path, monkeypatch):
        target = tmp_path / "x"
        target.mkdir()
        window._navigate_to(str(target))
        window._reveal_timer.stop()
        # A sibling of the target (not an ancestor): its rows cannot move it.
        monkeypatch.setattr(window._fs_model, "filePath", lambda _i: f"{target}y")
        window._on_fs_rows_changed([object()])
        assert not window._reveal_timer.isActive()

    def test_layout_changed_without_parents_triggers_reveal(self, window, tmp_path):
        window._navigate_to(str(tmp_path))
        window._reveal_timer.stop()
        window._on_fs_rows_changed([])
        assert window._reveal_timer.isActive()

    def test_no_pending_is_noop(self, window):
        window._pending_reveal = None
        window._on_fs_rows_changed([])
        assert not window._reveal_timer.isActive()
        window._reveal_pending()  # no crash

    def test_user_interaction_cancels(self, window, tmp_path):
        window._navigate_to(str(tmp_path))
        window._ui.treeDirectory.pressed.emit(window._fs_model.index(str(tmp_path)))
        assert window._pending_reveal is None
        assert not window._reveal_timer.isActive()

    def test_selection_moved_elsewhere_drops_pending(self, window, tmp_path):
        target = tmp_path / "x"
        other = tmp_path / "y"
        target.mkdir()
        other.mkdir()
        window._navigate_to(str(target))
        window._ui.treeDirectory.setCurrentIndex(window._fs_model.index(str(other)))
        window._reveal_pending()
        assert window._pending_reveal is None


# ---------------------------------------------------------------------------
# File → Open current folder
# ---------------------------------------------------------------------------


class TestOpenCurrentFolder:
    def test_opens_current_dir(self, window, tmp_path, monkeypatch):
        opened = []
        monkeypatch.setattr(_mwmod, "_open_folder", opened.append)
        window._files.current_dir = str(tmp_path)
        window._ui.actionOpenCurrentFolder.trigger()
        assert opened == [str(tmp_path)]

    @pytest.mark.parametrize("current", [None, "/nonexistent/xyz"])
    def test_no_folder_noop(self, window, monkeypatch, current):
        opened = []
        monkeypatch.setattr(_mwmod, "_open_folder", opened.append)
        window._files.current_dir = current
        window._on_open_current_folder()
        assert opened == []

    def test_shortcuts(self, window):
        keys = [k.toString() for k in window._ui.actionOpenCurrentFolder.shortcuts()]
        assert keys == ["Ctrl+Enter", "Ctrl+Return"]
        assert window._ui.actionFileOpen.shortcut().toString() == "Ctrl+O"

    def test_open_folder_uses_desktop_services(self, monkeypatch):
        urls = []
        monkeypatch.setattr(
            _mwmod.QDesktopServices, "openUrl", staticmethod(urls.append)
        )
        _mwmod._open_folder("/tmp")
        assert urls[0].toLocalFile() == "/tmp"


# ---------------------------------------------------------------------------
# _on_directory_selected  (lines 256-264)
# ---------------------------------------------------------------------------


class TestOnDirectorySelected:
    def test_no_selection_returns_early(self, window):
        window._ui.treeDirectory.clearSelection()
        window._on_directory_selected()  # no crash

    def test_valid_dir_via_mocked_model(self, window, tmp_path, monkeypatch):
        mock_idx = MagicMock()
        mock_idx.isValid.return_value = True
        monkeypatch.setattr(
            window._ui.treeDirectory.selectionModel(),
            "selectedIndexes",
            lambda: [mock_idx],
        )
        monkeypatch.setattr(window._fs_model, "filePath", lambda idx: str(tmp_path))
        window._on_directory_selected()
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
        monkeypatch.setattr(window._fs_model, "filePath", lambda idx: str(f))
        prev = window._files.current_dir
        window._on_directory_selected()
        assert window._files.current_dir == prev  # unchanged


# ---------------------------------------------------------------------------
# _reload_files  (lines 266-307)
# ---------------------------------------------------------------------------


class TestReloadFiles:
    def test_no_current_dir(self, window):
        window._files.current_dir = None
        window._files.reload()  # early return, no crash

    def test_nonexistent_dir(self, window):
        window._files.current_dir = "/nonexistent/path/xyz"
        window._files.reload()  # early return, no crash

    def test_loads_files(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        assert window._ui.tblFiles.topLevelItemCount() == 2

    def test_loads_with_subdir(self, window, tmp_path):
        work = tmp_path / "work"
        work.mkdir()
        (work / "file.txt").write_text("x")
        (work / "sub").mkdir()
        window._files.current_dir = str(work)
        window._ui.cmbMode.setCurrentIndex(2)  # files + dirs
        window._files.reload()
        assert window._ui.tblFiles.topLevelItemCount() == 2

    def test_recursive_mode(self, window, tmp_path):
        sub = tmp_path / "sub"
        sub.mkdir()
        (sub / "nested.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkRecursive.setChecked(True)
        window._files.reload()
        assert window._ui.tblFiles.topLevelItemCount() >= 1
        window._ui.chkRecursive.setChecked(False)

    def test_filter_pattern(self, window, tmp_path):
        (tmp_path / "abc.txt").write_text("x")
        (tmp_path / "xyz.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.edtFilter.setText("abc*")
        window._files.reload()
        assert window._ui.tblFiles.topLevelItemCount() == 1
        window._ui.edtFilter.setText("")

    def test_auto_preview_triggered(self, window, tmp_path, monkeypatch):
        window._files.current_dir = str(tmp_path)
        window._ui.chkAutoPreview.setChecked(True)
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        window._files.reload()
        assert called
        window._ui.chkAutoPreview.setChecked(False)

    def test_single_auto_preview_after_rename(self, window, tmp_path, monkeypatch):
        """After a rename, auto-preview runs once, for the final selection."""
        from pbrenamer.core import filetools

        src = tmp_path / "f.txt"
        src.write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.chkAutoPreview.setChecked(True)
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        monkeypatch.setattr(
            filetools,
            "execute_renames",
            lambda pairs, **_k: filetools.RenameResult(list(pairs)),
        )
        assert window._execute([(str(src), str(tmp_path / "g.txt"))], "t")
        assert called == [1]
        window._ui.chkAutoPreview.setChecked(False)

    def test_rename_button_disabled_after_reload(self, window, tmp_path):
        (tmp_path / "f.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.btnRename.setEnabled(True)
        window._files.reload()
        assert not window._ui.btnRename.isEnabled()


# ---------------------------------------------------------------------------
# _listing_unchanged / _on_fs_change
# ---------------------------------------------------------------------------


def test_profile_data_in_profile_menu(window):
    """Sidecar categories and histories belong to the profile: Profile menu."""
    ui = window._ui
    actions = ui.menuProfile.actions()
    assert actions.index(ui.actionSidecarFiles) == (
        actions.index(ui.actionProfileConfig) + 1
    )
    window._build_profile_menu()
    assert ui.actionSidecarFiles in ui.menuProfile.actions()
    assert actions.index(ui.actionHistory) == actions.index(ui.actionSidecarFiles) + 1
    menus = {a.text(): a.menu() for a in window.menuBar().actions()}
    edit = [a for a in menus["Edit"].actions() if not a.isSeparator()]
    assert edit == [
        ui.actionPreview,
        ui.actionClearPreview,
        ui.actionUndo,
        ui.actionRenumber,
        ui.actionRename,
        ui.actionSettings,
    ]


def test_ctrl_z_in_a_text_field_undoes_the_typing(window, qtbot):
    window.show()
    qtbot.waitExposed(window)
    edit = window._ui.edtFilter
    edit.setFocus()
    qtbot.keyClicks(edit, "abc")
    with qtbot.assertNotEmitted(window._actions.undo_requested):
        qtbot.keyClick(edit, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert edit.text() == ""


class TestRenamePrunesFolders:
    """Folders left empty by a rename, removed as the profile says."""

    @pytest.mark.parametrize(
        ("on_rename", "parents", "deep_kept", "sub_kept"),
        [
            (False, True, True, True),
            (True, False, False, True),
            (True, True, False, False),
        ],
    )
    def test_options(self, window, tmp_path, on_rename, parents, deep_kept, sub_kept):
        from pbrenamer import profiles

        data = profiles.load()
        data["files"].update(prune_dirs_on_rename=on_rename, prune_parent_dirs=parents)
        profiles.save(data)
        deep = tmp_path / "sub" / "deep"
        deep.mkdir(parents=True)
        src = deep / "f.txt"
        src.write_text("x")
        window._files.current_dir = str(tmp_path)
        assert window._execute([(str(src), str(tmp_path / "g.txt"))], "t")
        assert (tmp_path / "g.txt").is_file()
        assert deep.exists() is deep_kept
        assert (tmp_path / "sub").exists() is sub_kept
        assert tmp_path.is_dir()

    def test_emptied_displayed_folder_removed(self, window, tmp_path):
        from pbrenamer import profiles

        data = profiles.load()
        data["files"].update(prune_dirs_on_rename=True, prune_parent_dirs=True)
        profiles.save(data)
        folder = tmp_path / "top" / "shown"
        folder.mkdir(parents=True)
        src = folder / "f.txt"
        src.write_text("x")
        window._files.current_dir = str(folder)
        assert window._execute([(str(src), str(tmp_path / "g.txt"))], "t")
        assert not (tmp_path / "top").exists()
        assert window._files.current_dir == str(tmp_path)


class TestListingUnchanged:
    def test_true_when_listing_matches(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        assert window._files._listing_unchanged() is True

    def test_true_when_listing_matches_recursive(self, window, tmp_path):
        sub = tmp_path / "sub"
        sub.mkdir()
        (sub / "nested.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkRecursive.setChecked(True)
        window._files.reload()
        assert window._files._listing_unchanged() is True
        window._ui.chkRecursive.setChecked(False)

    def test_false_when_file_added(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        (tmp_path / "b.txt").write_text("x")
        assert window._files._listing_unchanged() is False

    def test_false_when_file_removed(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        (tmp_path / "b.txt").unlink()
        assert window._files._listing_unchanged() is False


class TestOnFsChange:
    def test_spurious_notification_does_not_reload(self, window, tmp_path, monkeypatch):
        # Directory content on disk still matches what's displayed — a
        # QFileSystemWatcher notification here is spurious (e.g. a desktop
        # indexer touching directory metadata) and must not trigger a
        # visible clear+repopulate of the file list.
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._files._on_fs_change()
        assert not called

    def test_real_change_triggers_reload(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        (tmp_path / "b.txt").write_text("x")
        window._files._on_fs_change()
        assert window._ui.tblFiles.topLevelItemCount() == 2

    def test_no_current_dir_is_noop(self, window):
        window._files.current_dir = None
        window._files._on_fs_change()  # no crash

    def test_nonexistent_dir_is_noop(self, window):
        window._files.current_dir = "/nonexistent/path/xyz"
        window._files._on_fs_change()  # no crash

    def test_preserves_selection_across_real_change(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item_a = _find_item(window, str(tmp_path / "a.txt"))
        item_a.setSelected(True)
        (tmp_path / "c.txt").write_text("x")
        window._files._on_fs_change()
        item_a = _find_item(window, str(tmp_path / "a.txt"))
        assert item_a.isSelected()


# ---------------------------------------------------------------------------
# _validate_search_input  (lines 319-338)
# ---------------------------------------------------------------------------


class TestValidateSearchInput:
    def test_pattern_mode_always_valid(self, window):
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("[{#}]")
        assert window._pattern._validate_search_input() is True
        assert window._ui.cmbPatternSearch.lineEdit().styleSheet() == ""

    def test_regex_mode_empty_is_valid(self, window):
        window._ui.radRegex.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("")
        assert window._pattern._validate_search_input() is True

    def test_regex_mode_valid_pattern(self, window):
        window._ui.radRegex.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("^foo.*")
        assert window._pattern._validate_search_input() is True
        assert window._ui.cmbPatternSearch.lineEdit().styleSheet() == ""

    def test_regex_mode_invalid_pattern(self, window):
        window._ui.radRegex.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("[invalid")
        assert window._pattern._validate_search_input() is False
        assert window._ui.cmbPatternSearch.lineEdit().styleSheet() != ""


# ---------------------------------------------------------------------------
# _validate_replace_input  (lines 340-360)
# ---------------------------------------------------------------------------


class TestValidateReplaceInput:
    def test_empty_is_valid(self, window):
        window._ui.cmbPatternDest.setCurrentText("")
        assert window._pattern._validate_replace_input() is True
        assert window._ui.cmbPatternDest.lineEdit().styleSheet() == ""

    def test_valid_template(self, window):
        window._ui.cmbPatternDest.setCurrentText("{0}")
        assert window._pattern._validate_replace_input() is True
        assert window._ui.cmbPatternDest.lineEdit().styleSheet() == ""

    def test_syntax_error(self, window):
        window._ui.cmbPatternDest.setCurrentText("{bad{nested}}")
        assert window._pattern._validate_replace_input() is False
        assert window._ui.cmbPatternDest.lineEdit().styleSheet() != ""

    def test_mode_incompatibility(self, window):
        # {1} (group reference) is invalid in plain-text mode
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbPatternDest.setCurrentText("{1}")
        assert window._pattern._validate_replace_input() is False
        assert window._ui.cmbPatternDest.lineEdit().styleSheet() != ""


# ---------------------------------------------------------------------------
# Signal handlers  (lines 362-379)
# ---------------------------------------------------------------------------


class TestSignalHandlers:
    def test_on_search_text_changed_no_auto(self, window):
        window._ui.chkAutoPreview.setChecked(False)
        window._ui.cmbPatternSearch.setCurrentText("test")
        # no crash, timer not started

    def test_on_search_text_changed_with_auto(self, window):
        window._ui.chkAutoPreview.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("test")
        assert window._actions._preview_timer.isActive()
        window._actions._preview_timer.stop()
        window._ui.chkAutoPreview.setChecked(False)

    def test_on_replace_text_changed_no_auto(self, window):
        window._ui.chkAutoPreview.setChecked(False)
        window._ui.cmbPatternDest.setCurrentText("{0}")

    def test_on_replace_text_changed_with_auto(self, window):
        window._ui.chkAutoPreview.setChecked(True)
        window._ui.cmbPatternDest.setCurrentText("{0}")
        assert window._actions._preview_timer.isActive()
        window._actions._preview_timer.stop()
        window._ui.chkAutoPreview.setChecked(False)

    def test_on_mode_changed_no_auto(self, window):
        window._ui.chkAutoPreview.setChecked(False)
        window._ui.radRegex.setChecked(True)
        window._pattern._on_mode_changed()

    def test_on_mode_changed_with_auto(self, window, monkeypatch):
        window._ui.chkAutoPreview.setChecked(True)
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        window._pattern._on_mode_changed()
        assert called
        window._ui.chkAutoPreview.setChecked(False)


# ---------------------------------------------------------------------------
# _update_search_add_button / _update_replace_add_button  (lines 385-413)
# ---------------------------------------------------------------------------


class TestUpdateAddButtons:
    def test_search_empty_pattern_disabled(self, window):
        window._ui.cmbPatternSearch.setCurrentText("")
        window._pattern._update_search_add_button()
        assert not window._ui.btnSearchAdd.isEnabled()

    def test_search_invalid_regex_disabled(self, window):
        window._ui.radRegex.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("[invalid")
        window._pattern._update_search_add_button()
        assert not window._ui.btnSearchAdd.isEnabled()

    def test_search_already_in_combo_disabled(self, window):
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.addItem("existing", "pattern")
        window._ui.cmbPatternSearch.setCurrentText("existing")
        window._pattern._update_search_add_button()
        assert not window._ui.btnSearchAdd.isEnabled()

    def test_search_new_pattern_enabled(self, window):
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("brand_new_xyz_pattern")
        window._pattern._update_search_add_button()
        assert window._ui.btnSearchAdd.isEnabled()

    def test_replace_empty_disabled(self, window):
        window._ui.cmbPatternDest.setCurrentText("")
        window._pattern._update_replace_add_button()
        assert not window._ui.btnReplaceAdd.isEnabled()

    def test_replace_invalid_syntax_disabled(self, window):
        window._ui.cmbPatternDest.setCurrentText("{bad{")
        window._pattern._update_replace_add_button()
        assert not window._ui.btnReplaceAdd.isEnabled()

    def test_replace_already_in_combo_disabled(self, window):
        window._ui.cmbPatternDest.addItem("existing_repl")
        window._ui.cmbPatternDest.setCurrentText("existing_repl")
        window._pattern._update_replace_add_button()
        assert not window._ui.btnReplaceAdd.isEnabled()

    def test_replace_new_pattern_enabled(self, window):
        window._ui.cmbPatternDest.setCurrentText("brand_new_xyz_replace")
        window._pattern._update_replace_add_button()
        assert window._ui.btnReplaceAdd.isEnabled()


# ---------------------------------------------------------------------------
# rule() — widgets → planner.Rule
# ---------------------------------------------------------------------------


class TestRule:
    def test_none_without_search(self, window):
        window._ui.cmbPatternSearch.setCurrentText("")
        assert window._pattern.rule() is None

    def test_none_with_invalid_regex(self, window):
        window._ui.radRegex.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("(")
        assert window._pattern.rule() is None

    def test_none_with_invalid_replacement(self, window):
        window._ui.cmbPatternSearch.setCurrentText("{X}")
        window._ui.cmbPatternDest.setCurrentText("{bad{")
        assert window._pattern.rule() is None

    @pytest.mark.parametrize(
        ("radio", "mode"),
        [("radPattern", "pattern"), ("radRegex", "regex"), ("radPlainText", "plain")],
    )
    def test_search_mode(self, window, radio, mode):
        getattr(window._ui, radio).setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("a")
        window._ui.cmbPatternDest.setCurrentText("b")
        rule = window._pattern.rule()
        assert (rule.search, rule.replace, rule.mode) == ("a", "b", mode)

    def test_no_post_processing(self, window):
        window._ui.cmbPatternSearch.setCurrentText("a")
        window._ui.cmbSpaces.setCurrentIndex(0)
        window._ui.cmbCaps.setCurrentIndex(0)
        window._ui.chkRemoveAccents.setChecked(False)
        window._ui.chkRemoveDuplicates.setChecked(False)
        rule = window._pattern.rule()
        assert rule.spaces is None
        assert rule.capitalization is None
        assert not rule.remove_accents
        assert not rule.remove_duplicates

    def test_post_processing(self, window):
        window._ui.cmbPatternSearch.setCurrentText("a")
        window._ui.cmbSpaces.setCurrentIndex(1)  # index 1 = mode 0 = space→underscore
        window._ui.cmbCaps.setCurrentIndex(1)  # index 1 = mode 0 = UPPERCASE
        window._ui.chkRemoveAccents.setChecked(True)
        window._ui.chkRemoveDuplicates.setChecked(True)
        window._ui.chkCaseInsensitive.setChecked(True)
        rule = window._pattern.rule()
        assert (rule.spaces, rule.capitalization) == (0, 0)
        assert rule.remove_accents and rule.remove_duplicates
        assert rule.case_insensitive


# ---------------------------------------------------------------------------
# _on_clear_preview  (lines 666-670)
# ---------------------------------------------------------------------------


class TestOnClearPreview:
    def test_clears_column_and_disables_button(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = window._ui.tblFiles.topLevelItem(0)
        item.setText(1, "preview")
        window._ui.btnRename.setEnabled(True)
        window._files.clear_preview()
        assert not window._ui.btnRename.isEnabled()
        assert item.text(1) == ""

    def test_noop_when_empty(self, window):
        window._files.clear_preview()  # no crash when no items


# ---------------------------------------------------------------------------
# Pattern help dialogs  (lines 674-702)
# ---------------------------------------------------------------------------


class TestPatternHelp:
    def test_search_help_created_on_first_call(self, window):
        window._pattern._on_search_help()
        assert window._pattern._search_help is not None

    def test_search_help_raised_if_visible(self, window, monkeypatch):
        window._pattern._on_search_help()
        dlg = window._pattern._search_help
        monkeypatch.setattr(dlg, "isVisible", lambda: True)
        raised = []
        monkeypatch.setattr(dlg, "raise_", lambda: raised.append(1))
        window._pattern._on_search_help()
        assert raised

    def test_search_help_shown_if_hidden(self, window, monkeypatch):
        window._pattern._on_search_help()
        dlg = window._pattern._search_help
        monkeypatch.setattr(dlg, "isVisible", lambda: False)
        shown = []
        monkeypatch.setattr(dlg, "show", lambda: shown.append(1))
        window._pattern._on_search_help()
        assert shown

    def test_replace_help_created_on_first_call(self, window):
        window._pattern._on_replace_help()
        assert window._pattern._replace_help is not None

    def test_replace_help_raised_if_visible(self, window, monkeypatch):
        window._pattern._on_replace_help()
        dlg = window._pattern._replace_help
        monkeypatch.setattr(dlg, "isVisible", lambda: True)
        raised = []
        monkeypatch.setattr(dlg, "raise_", lambda: raised.append(1))
        window._pattern._on_replace_help()
        assert raised


# ---------------------------------------------------------------------------
# Post-process changed / current search mode  (lines 706-716)
# ---------------------------------------------------------------------------


class TestPostProcessAndMode:
    def test_post_process_no_auto(self, window):
        window._ui.chkAutoPreview.setChecked(False)
        window._pattern._on_post_process_changed()  # no crash

    def test_post_process_with_auto(self, window, monkeypatch):
        window._ui.chkAutoPreview.setChecked(True)
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        window._pattern._on_post_process_changed()
        assert called
        window._ui.chkAutoPreview.setChecked(False)

    def test_current_mode_regex(self, window):
        window._ui.radRegex.setChecked(True)
        assert window._pattern._current_search_mode() == "regex"

    def test_current_mode_plain(self, window):
        window._ui.radPlainText.setChecked(True)
        assert window._pattern._current_search_mode() == "plain"

    def test_current_mode_pattern(self, window):
        window._ui.radPattern.setChecked(True)
        assert window._pattern._current_search_mode() == "pattern"


# ---------------------------------------------------------------------------
# Pattern history add / preset selection  (lines 719-761)
# ---------------------------------------------------------------------------


class TestPatternHistory:
    def test_on_add_search(self, window):
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("unique_test_pattern_xyz")
        window._pattern._on_add_search()
        assert window._ui.cmbPatternSearch.itemText(0) == "unique_test_pattern_xyz"

    def test_on_add_search_empty_noop(self, window):
        count_before = window._ui.cmbPatternSearch.count()
        window._ui.cmbPatternSearch.setCurrentText("")
        window._pattern._on_add_search()
        assert window._ui.cmbPatternSearch.count() == count_before

    def test_on_add_replace(self, window):
        window._ui.cmbPatternDest.setCurrentText("unique_replace_xyz")
        window._pattern._on_add_replace()
        assert window._ui.cmbPatternDest.itemText(0) == "unique_replace_xyz"

    def test_on_add_replace_empty_noop(self, window):
        count_before = window._ui.cmbPatternDest.count()
        window._ui.cmbPatternDest.setCurrentText("")
        window._pattern._on_add_replace()
        assert window._ui.cmbPatternDest.count() == count_before

    def test_on_search_preset_selected_negative_noop(self, window):
        window._pattern._on_search_preset_selected(-1)  # no crash

    def test_on_search_preset_selected_regex(self, window):
        window._ui.cmbPatternSearch.addItem("^test$", "regex")
        idx = window._ui.cmbPatternSearch.count() - 1
        window._pattern._on_search_preset_selected(idx)
        assert window._ui.radRegex.isChecked()

    def test_on_search_preset_selected_plain(self, window):
        window._ui.cmbPatternSearch.addItem("hello", "plain")
        idx = window._ui.cmbPatternSearch.count() - 1
        window._pattern._on_search_preset_selected(idx)
        assert window._ui.radPlainText.isChecked()

    def test_on_search_preset_selected_pattern(self, window):
        window._ui.cmbPatternSearch.addItem("{L}", "pattern")
        idx = window._ui.cmbPatternSearch.count() - 1
        window._pattern._on_search_preset_selected(idx)
        assert window._ui.radPattern.isChecked()

    def test_on_search_preset_selected_unknown_mode_noop(self, window):
        window._ui.cmbPatternSearch.addItem("test", "unknown_mode")
        idx = window._ui.cmbPatternSearch.count() - 1
        window._pattern._on_search_preset_selected(idx)  # no crash

    def test_on_replace_preset_selected_negative_noop(self, window):
        window._pattern._on_replace_preset_selected(-1)  # no crash

    def test_on_replace_preset_selected(self, window):
        window._ui.cmbPatternDest.addItem("my_replace")
        idx = window._ui.cmbPatternDest.count() - 1
        window._pattern._on_replace_preset_selected(idx)
        assert window._ui.cmbPatternDest.currentIndex() == 0

    def test_on_replace_preset_selected_empty_noop(self, window):
        window._ui.cmbPatternDest.addItem("")
        idx = window._ui.cmbPatternDest.count() - 1
        window._pattern._on_replace_preset_selected(idx)  # no crash

    def test_on_search_preset_selected_does_not_touch_replace(self, window):
        window._ui.cmbPatternDest.addItem("z_older_replace")
        window._ui.cmbPatternDest.addItem("in_progress_replace")
        window._ui.cmbPatternDest.setCurrentText("in_progress_replace")
        window._ui.cmbPatternSearch.addItem("{L}", "pattern")
        idx = window._ui.cmbPatternSearch.count() - 1
        window._pattern._on_search_preset_selected(idx)
        assert window._ui.cmbPatternDest.currentText() == "in_progress_replace"

    def test_on_replace_preset_selected_does_not_touch_search(self, window):
        window._ui.cmbPatternSearch.addItem("z_older_search", "plain")
        window._ui.cmbPatternSearch.addItem("in_progress_search", "plain")
        window._ui.cmbPatternSearch.setCurrentText("in_progress_search")
        window._ui.cmbPatternDest.addItem("my_replace")
        idx = window._ui.cmbPatternDest.count() - 1
        window._pattern._on_replace_preset_selected(idx)
        assert window._ui.cmbPatternSearch.currentText() == "in_progress_search"


# ---------------------------------------------------------------------------
# Named saves  (lines 765-855)
# ---------------------------------------------------------------------------


class TestNamedSaves:
    def test_populate_named_saves_empty(self, window):
        window._pattern._populate_named_saves()  # no crash

    def test_populate_named_saves_with_entries(self, window):
        window._presets.set_save("preset_a", {"search_pattern": "x"})
        window._pattern._populate_named_saves()
        texts = [
            window._ui.cmbNamedSaves.itemText(i)
            for i in range(window._ui.cmbNamedSaves.count())
        ]
        assert "preset_a" in texts

    def test_update_save_buttons_empty_name(self, window):
        window._ui.cmbNamedSaves.setCurrentText("")
        window._pattern._update_save_buttons()
        assert not window._ui.btnSaveSave.isEnabled()
        assert not window._ui.btnSaveDelete.isEnabled()

    def test_update_save_buttons_invalid_name(self, window):
        window._ui.cmbNamedSaves.setCurrentText("invalid name!")
        window._pattern._update_save_buttons()
        assert not window._ui.btnSaveSave.isEnabled()

    def test_update_save_buttons_valid_new_name(self, window):
        window._ui.cmbNamedSaves.setCurrentText("valid_name")
        window._pattern._update_save_buttons()
        assert window._ui.btnSaveSave.isEnabled()
        assert not window._ui.btnSaveDelete.isEnabled()

    def test_update_save_buttons_existing_name(self, window):
        window._presets.set_save("exists", {"search_pattern": "x"})
        window._pattern._populate_named_saves()
        window._ui.cmbNamedSaves.setCurrentText("exists")
        window._pattern._update_save_buttons()
        assert window._ui.btnSaveDelete.isEnabled()

    def test_on_save_name_changed(self, window):
        window._ui.cmbNamedSaves.setCurrentText("test")
        window._pattern._on_save_name_changed()  # no crash

    def test_on_named_save_selected_negative_noop(self, window):
        window._pattern._on_named_save_selected(-1)  # no crash

    def test_on_named_save_selected_missing_noop(self, window):
        window._ui.cmbNamedSaves.addItem("ghost")
        window._pattern._on_named_save_selected(window._ui.cmbNamedSaves.count() - 1)

    def test_on_named_save_selected_applies_config(self, window):
        window._presets.set_save(
            "saved", {"search_pattern": "hello", "search_mode": "plain"}
        )
        window._pattern._populate_named_saves()
        idx = next(
            i
            for i in range(window._ui.cmbNamedSaves.count())
            if window._ui.cmbNamedSaves.itemText(i) == "saved"
        )
        window._pattern._on_named_save_selected(idx)
        assert window._ui.cmbPatternSearch.currentText() == "hello"
        assert window._ui.radPlainText.isChecked()

    def test_collect_save_config_keys(self, window):
        cfg = window._pattern._collect_save_config()
        for key in (
            "search_pattern",
            "replace_pattern",
            "search_mode",
            "case_insensitive",
            "sidecar_mode",
        ):
            assert key in cfg

    def test_collect_save_config_with_filter(self, window):
        window._ui.edtFilter.setText("*.jpg")
        cfg = window._pattern._collect_save_config()
        assert cfg.get("filter") == "*.jpg"
        window._ui.edtFilter.setText("")

    def test_collect_save_config_no_filter_when_empty(self, window):
        window._ui.edtFilter.setText("")
        cfg = window._pattern._collect_save_config()
        assert "filter" not in cfg

    def test_apply_save_config_regex(self, window):
        window._pattern._apply_save_config({"search_mode": "regex"})
        assert window._ui.radRegex.isChecked()

    def test_apply_save_config_plain(self, window):
        window._pattern._apply_save_config({"search_mode": "plain"})
        assert window._ui.radPlainText.isChecked()

    def test_apply_save_config_pattern(self, window):
        window._pattern._apply_save_config({"search_mode": "pattern"})
        assert window._ui.radPattern.isChecked()

    def test_apply_save_config_full(self, window):
        cfg = {
            "search_pattern": "hello",
            "search_mode": "plain",
            "case_insensitive": True,
            "replace_pattern": "{0}",
            "separator": 1,
            "remove_accents": True,
            "remove_duplicates": True,
            "case": 1,
            "extension_mode": "lower",
            "sidecar_mode": True,
        }
        window._pattern._apply_save_config(cfg)
        assert window._ui.cmbPatternSearch.currentText() == "hello"
        assert window._ui.chkCaseInsensitive.isChecked()
        assert window._ui.chkRemoveAccents.isChecked()
        assert window._ui.chkRemoveDuplicates.isChecked()
        assert window._ui.cmbExtensionMode.currentData() == "lower"
        assert window._ui.cmbSpaces.currentIndex() == 1
        assert window._ui.cmbCaps.currentIndex() == 1
        assert window._ui.chkSidecarMode.isChecked()

    def test_apply_save_config_migrates_legacy_keep_extension(self, window):
        window._pattern._apply_save_config({"keep_extension": False})
        assert window._ui.cmbExtensionMode.currentData() == "modify"
        window._pattern._apply_save_config({"keep_extension": True})
        assert window._ui.cmbExtensionMode.currentData() == "keep"

    def test_apply_save_config_filter_triggers_reload(
        self, window, tmp_path, monkeypatch
    ):
        window._files.current_dir = str(tmp_path)
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._pattern._apply_save_config({"filter": "*.txt"})
        assert called

    def test_apply_save_config_filter_unchanged_no_reload(
        self, window, tmp_path, monkeypatch
    ):
        window._files.current_dir = str(tmp_path)
        window._ui.edtFilter.setText("*.txt")
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._pattern._apply_save_config({"filter": "*.txt"})
        assert not called

    def test_on_save_save(self, window):
        window._ui.cmbNamedSaves.setCurrentText("mypreset")
        window._pattern._on_save_save()
        assert "mypreset" in window._presets.get_saves()

    def test_on_save_save_invalid_name_noop(self, window):
        window._ui.cmbNamedSaves.setCurrentText("invalid!")
        window._pattern._on_save_save()  # no crash

    def test_on_save_delete(self, window):
        window._presets.set_save("to_del", {"search_pattern": "x"})
        window._pattern._populate_named_saves()
        window._ui.cmbNamedSaves.setCurrentText("to_del")
        window._pattern._on_save_delete()
        assert "to_del" not in window._presets.get_saves()

    def test_on_save_delete_missing_noop(self, window):
        window._ui.cmbNamedSaves.setCurrentText("ghost")
        window._pattern._on_save_delete()  # no crash


# ---------------------------------------------------------------------------
# Rename / Undo  (lines 859-915)
# ---------------------------------------------------------------------------


class TestRenameUndo:
    def test_on_rename_with_selection_uses_selection(self, window, tmp_path):
        # Line 315: _active_items() returns selected items when a selection exists.
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        # Select only the first item
        item0 = window._ui.tblFiles.topLevelItem(0)
        item1 = window._ui.tblFiles.topLevelItem(1)
        window._ui.tblFiles.setCurrentItem(item0)
        item0.setSelected(True)
        item1.setSelected(False)
        assert len(window._files.active_items()) == 1
        assert window._files.active_items()[0] is item0

    def test_on_rename_no_preview_noop(self, window, tmp_path):
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._on_rename()  # all items have empty preview → early return

    def test_on_rename_same_name_noop(self, window, tmp_path):
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = window._ui.tblFiles.topLevelItem(0)
        item.setText(1, "file.txt")  # same name → no rename needed
        window._on_rename()

    def test_on_rename_skips_error_flagged_rows(self, window, tmp_path):
        # A row with non-empty column-1 text but the field-error flag set
        # (Qt.ItemDataRole.UserRole on column 1) must never be used as a
        # rename target, even if _on_rename() is invoked directly bypassing
        # btnRename's disabled state (the only other guard against this).
        f = tmp_path / "file.txt"
        f.write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = _find_item(window, str(f))
        item.setText(1, "⚠ some error text")
        item.setData(1, Qt.ItemDataRole.UserRole, True)
        window._on_rename()
        assert (tmp_path / "file.txt").exists()
        assert not (tmp_path / "⚠ some error text").exists()

    def test_on_rename_success(self, window, tmp_path):
        f = tmp_path / "original.txt"
        f.write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = _find_item(window, str(f))
        assert item is not None
        item.setText(1, "renamed.txt")
        window._on_rename()
        assert (tmp_path / "renamed.txt").exists()
        assert not (tmp_path / "original.txt").exists()

    def test_on_rename_adds_to_undo(self, window, tmp_path):
        f = tmp_path / "orig.txt"
        f.write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = _find_item(window, str(f))
        item.setText(1, "new.txt")
        assert len(window._undo) == 0
        window._on_rename()
        assert len(window._undo) == 1

    def test_on_rename_error_shows_warning(self, window, tmp_path, monkeypatch):
        (tmp_path / "source.txt").write_text("x")
        (tmp_path / "conflict.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = _find_item(window, str(tmp_path / "source.txt"))
        assert item is not None
        item.setText(1, "conflict.txt")
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._on_rename()
        mock_warn.assert_called_once()
        assert (tmp_path / "source.txt").exists()

    def test_on_undo(self, window, tmp_path, monkeypatch):
        window._files.current_dir = str(tmp_path)
        called = []
        monkeypatch.setattr(window._undo, "undo", lambda step=None: called.append(1))
        window._on_undo()
        assert called

    def test_on_rename_conflict_lists_targets(self, window, tmp_path):
        (tmp_path / "source.txt").write_text("x")
        (tmp_path / "conflict.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        _find_item(window, str(tmp_path / "source.txt")).setText(1, "conflict.txt")
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._on_rename()
        text = mock_warn.call_args[0][2]
        assert "Nothing was renamed." in text
        assert "source.txt → " in text
        assert len(window._undo) == 0

    def test_on_rename_rollback_shows_os_error(self, window, tmp_path, monkeypatch):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        _find_item(window, str(tmp_path / "a.txt")).setText(1, "b.txt")

        def _fail(*_a):
            raise OSError("disk full")

        monkeypatch.setattr(_mwmod.filetools.shutil, "move", _fail)
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._on_rename()
        assert "disk full" in mock_warn.call_args[0][2]
        assert (tmp_path / "a.txt").exists()

    def test_on_rename_swap(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("A")
        (tmp_path / "b.txt").write_text("B")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        _find_item(window, str(tmp_path / "a.txt")).setText(1, "b.txt")
        _find_item(window, str(tmp_path / "b.txt")).setText(1, "a.txt")
        window._files.refresh_conflicts()
        assert window._ui.btnRename.isEnabled()
        window._on_rename()
        assert (tmp_path / "a.txt").read_text() == "B"

    def test_on_rename_into_sub_directory_and_undo(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        _find_item(window, str(tmp_path / "a.txt")).setText(1, "sub/a.txt")
        window._on_rename()
        assert (tmp_path / "sub" / "a.txt").exists()
        window._on_undo()
        assert sorted(os.listdir(tmp_path)) == ["a.txt"]

    def test_on_undo_error_shows_warning(self, window, tmp_path, monkeypatch):
        window._files.current_dir = str(tmp_path)

        def _fail(step=None):
            raise _mwmod.UndoError("gone")

        monkeypatch.setattr(window._undo, "undo", _fail)
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._on_undo()
        assert mock_warn.call_args[0][2] == "gone"

    def test_refresh_undo_button_empty(self, window):
        window._actions.refresh_undo()
        assert not window._ui.btnUndo.isEnabled()

    def test_refresh_undo_button_with_entry(self, window, tmp_path):
        f1 = tmp_path / "a.txt"
        f2 = tmp_path / "b.txt"
        f1.write_text("x")
        f1.rename(f2)
        window._undo.add_batch([(str(f1), str(f2))])
        window._actions.refresh_undo()
        assert window._ui.btnUndo.isEnabled()
        assert "1" in window._ui.btnUndo.text()

    def test_refresh_undo_button_multiple(self, window, tmp_path):
        for i in range(3):
            f = tmp_path / f"f{i}.txt"
            f.write_text("x")
            window._undo.add_batch([(str(f), str(tmp_path / f"g{i}.txt"))])
        window._actions.refresh_undo()
        assert "3" in window._ui.btnUndo.text()


# ---------------------------------------------------------------------------
# _on_files_dropped (drag'n'drop)
# ---------------------------------------------------------------------------


def _mock_conflict_choice(monkeypatch, role):
    """Force the aggregated overwrite QMessageBox to resolve as *role*."""

    def fake_exec(self):
        return 0

    def fake_clicked(self):
        for b in self.buttons():
            if self.buttonRole(b) == role:
                return b
        return None

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    monkeypatch.setattr(QMessageBox, "clickedButton", fake_clicked)


class TestFilesDropped:
    def test_move_success(self, window, tmp_path):
        src_dir = tmp_path / "src"
        dst_dir = tmp_path / "dst"
        src_dir.mkdir()
        dst_dir.mkdir()
        f = src_dir / "a.txt"
        f.write_text("x")

        window._files._on_files_dropped([str(f)], str(dst_dir), True)

        assert not f.exists()
        assert (dst_dir / "a.txt").exists()
        assert len(window._undo) == 1

    def test_move_keeps_emptied_source_by_default(self, window, tmp_path):
        src_dir = tmp_path / "src"
        (tmp_path / "dst").mkdir()
        src_dir.mkdir()
        (src_dir / "a.txt").write_text("x")
        window._files._on_files_dropped(
            [str(src_dir / "a.txt")], str(tmp_path / "dst"), True
        )
        assert src_dir.is_dir()

    @pytest.mark.parametrize(("parents", "shown"), [(False, "top"), (True, "")])
    def test_move_prunes_emptied_displayed_folder(
        self, window, tmp_path, parents, shown
    ):
        from pbrenamer import profiles

        data = profiles.load()
        data["files"].update(prune_dirs_on_move=True, prune_parent_dirs=parents)
        profiles.save(data)
        folder = tmp_path / "top" / "shown"
        folder.mkdir(parents=True)
        dst_dir = tmp_path / "dst"
        dst_dir.mkdir()
        f = folder / "a.txt"
        f.write_text("x")
        window._files.current_dir = str(folder)
        window._files._on_files_dropped([str(f)], str(dst_dir), True)
        assert not folder.exists()
        assert window._files.current_dir == str(tmp_path / shown)
        window._on_undo()
        assert f.read_text() == "x"

    def test_copy_success_undoable(self, window, tmp_path):
        src_dir = tmp_path / "src"
        dst_dir = tmp_path / "dst"
        src_dir.mkdir()
        dst_dir.mkdir()
        f = src_dir / "a.txt"
        f.write_text("x")

        window._files._on_files_dropped([str(f)], str(dst_dir), False)

        assert f.exists()  # original untouched
        assert (dst_dir / "a.txt").exists()
        assert len(window._undo) == 1
        window._on_undo()
        assert f.exists()
        assert not (dst_dir / "a.txt").exists()

    def test_move_directory(self, window, tmp_path):
        dst_dir = tmp_path / "dst"
        dst_dir.mkdir()
        src_sub = tmp_path / "sub"
        src_sub.mkdir()
        (src_sub / "inner.txt").write_text("x")

        window._files._on_files_dropped([str(src_sub)], str(dst_dir), True)

        assert not src_sub.exists()
        assert (dst_dir / "sub" / "inner.txt").exists()

    def test_noop_when_dropped_onto_own_parent(self, window, tmp_path):
        f = tmp_path / "a.txt"
        f.write_text("x")

        window._files._on_files_dropped([str(f)], str(tmp_path), True)

        assert f.exists()
        assert len(window._undo) == 0

    def test_directory_into_itself_reports_error(self, window, tmp_path, monkeypatch):
        src_dir = tmp_path / "parent"
        child = src_dir / "child"
        child.mkdir(parents=True)

        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._files._on_files_dropped([str(src_dir)], str(child), True)

        mock_warn.assert_called_once()
        assert src_dir.exists()

    def test_stale_source_path_ignored(self, window, tmp_path):
        dst_dir = tmp_path / "dst"
        dst_dir.mkdir()
        missing = tmp_path / "gone.txt"

        window._files._on_files_dropped([str(missing)], str(dst_dir), True)

        assert list(dst_dir.iterdir()) == []

    def test_invalid_target_dir_noop(self, window, tmp_path):
        f = tmp_path / "a.txt"
        f.write_text("x")

        window._files._on_files_dropped(
            [str(f)], str(tmp_path / "does-not-exist"), True
        )

        assert f.exists()

    def test_conflict_cancel_aborts_everything(self, window, tmp_path, monkeypatch):
        dst_dir = tmp_path / "dst"
        dst_dir.mkdir()
        src = tmp_path / "a.txt"
        src.write_text("source")
        (dst_dir / "a.txt").write_text("existing")

        _mock_conflict_choice(monkeypatch, QMessageBox.ButtonRole.RejectRole)
        window._files._on_files_dropped([str(src)], str(dst_dir), True)

        assert src.exists()
        assert (dst_dir / "a.txt").read_text() == "existing"

    def test_conflict_skip_keeps_existing(self, window, tmp_path, monkeypatch):
        dst_dir = tmp_path / "dst"
        dst_dir.mkdir()
        conflicting = tmp_path / "a.txt"
        conflicting.write_text("source")
        clean = tmp_path / "b.txt"
        clean.write_text("clean")
        (dst_dir / "a.txt").write_text("existing")

        _mock_conflict_choice(monkeypatch, QMessageBox.ButtonRole.NoRole)
        window._files._on_files_dropped(
            [str(conflicting), str(clean)], str(dst_dir), True
        )

        assert conflicting.exists()  # skipped, move never happened
        assert (dst_dir / "a.txt").read_text() == "existing"
        assert not clean.exists()  # non-conflicting entry still moved
        assert (dst_dir / "b.txt").exists()

    def test_conflict_overwrite_replaces_existing(self, window, tmp_path, monkeypatch):
        dst_dir = tmp_path / "dst"
        dst_dir.mkdir()
        src = tmp_path / "a.txt"
        src.write_text("source")
        (dst_dir / "a.txt").write_text("existing")

        _mock_conflict_choice(monkeypatch, QMessageBox.ButtonRole.YesRole)
        window._files._on_files_dropped([str(src)], str(dst_dir), True)

        assert not src.exists()
        assert (dst_dir / "a.txt").read_text() == "source"

    def test_move_error_shows_warning(self, window, tmp_path, monkeypatch):
        dst_dir = tmp_path / "dst"
        dst_dir.mkdir()
        src = tmp_path / "a.txt"
        src.write_text("x")

        monkeypatch.setattr(
            _flmod.filetools, "move_path", lambda *a, **kw: (False, "boom")
        )
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._files._on_files_dropped([str(src)], str(dst_dir), True)

        mock_warn.assert_called_once()

    def test_reloads_file_list_on_success(self, window, tmp_path, monkeypatch):
        dst_dir = tmp_path / "dst"
        dst_dir.mkdir()
        src = tmp_path / "a.txt"
        src.write_text("x")
        window._files.current_dir = str(dst_dir)

        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._files._on_files_dropped([str(src)], str(dst_dir), True)

        assert called


# ---------------------------------------------------------------------------
# Window / toolbar state  (lines 919-964)
# ---------------------------------------------------------------------------


class TestWindowState:
    def test_restore_window_state_no_saved_state(self, window):
        window._restore_window_state()  # no crash when nothing saved

    def test_close_event_saves_last_dir(self, window, tmp_path):
        window._files.current_dir = str(tmp_path)
        window.close()
        assert get_last_dir() == str(tmp_path)

    def test_close_event_no_dir_does_not_crash(self, window):
        window._files.current_dir = None
        window.close()  # no crash

    def test_close_event_saves_toolbar_when_enabled(self, window):
        set_restore_toolbar_state(True)
        window._ui.cmbMode.setCurrentIndex(1)
        window.close()
        state = get_toolbar_state()
        assert state.get("mode") == 1

    def test_collect_toolbar_state_keys(self, window):
        state = window._options.collect_state()
        for key in (
            "mode",
            "recursive",
            "extension_mode",
            "sidecar_mode",
            "auto_preview",
            "filter",
        ):
            assert key in state

    def test_restore_toolbar_state_empty(self, window):
        window._options.restore_state()  # no crash with empty state

    def test_restore_toolbar_state_full(self, window):
        set_toolbar_state(
            {
                "mode": 1,
                "recursive": True,
                "extension_mode": "lower",
                "sidecar_mode": True,
                "auto_preview": False,
                "filter": "*.jpg",
            }
        )
        window._options.restore_state()
        assert window._ui.cmbMode.currentIndex() == 1
        assert window._ui.chkRecursive.isChecked()
        assert window._ui.cmbExtensionMode.currentData() == "lower"
        assert window._ui.chkSidecarMode.isChecked()
        assert window._ui.edtFilter.text() == "*.jpg"

    def test_restore_toolbar_state_migrates_legacy_keep_extension(self, window):
        set_toolbar_state({"keep_extension": False})
        window._options.restore_state()
        assert window._ui.cmbExtensionMode.currentData() == "modify"
        # restore defaults
        window._ui.cmbMode.setCurrentIndex(0)
        window._ui.chkRecursive.setChecked(False)
        window._ui.edtFilter.setText("")

    def test_restore_toolbar_state_invalid_mode_ignored(self, window):
        set_toolbar_state({"mode": 999})
        window._options.restore_state()  # out-of-range index → not set


# ---------------------------------------------------------------------------
# Auto-preview toggle  (lines 968-972)
# ---------------------------------------------------------------------------


class TestAutoPreviewToggle:
    def test_toggled_on_calls_preview(self, window, monkeypatch):
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        window._actions._on_auto_preview_toggled(True)
        assert called

    def test_toggled_off_stops_timer(self, window):
        window._actions._preview_timer.start(10000)
        window._actions._on_auto_preview_toggled(False)
        assert not window._actions._preview_timer.isActive()


# ---------------------------------------------------------------------------
# Menu handlers  (lines 976-987)
# ---------------------------------------------------------------------------


class TestMenuHandlers:
    def test_on_quit(self, window, monkeypatch):
        called = []
        monkeypatch.setattr(
            QApplication, "quit", staticmethod(lambda: called.append(1))
        )
        window._on_quit()
        assert called

    def test_on_history(self, window, monkeypatch):
        from pbrenamer.ui.history_dialog import HistoryDialog

        monkeypatch.setattr(HistoryDialog, "exec", lambda self: 0)
        window._on_history()

    def test_on_settings(self, window, monkeypatch):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        monkeypatch.setattr(SettingsDialog, "exec", lambda self: 0)
        window._on_settings()

    def test_on_settings_resizes_viewer_icons(self, window, monkeypatch, tmp_path):
        from PIL import Image
        from PySide6.QtCore import QSize

        from pbrenamer import settings
        from pbrenamer.ui.settings_dialog import SettingsDialog

        path = tmp_path / "a.png"
        Image.new("RGB", (4, 4)).save(path)
        window._file_actions.show_in_viewer(str(path))
        viewer = window._file_actions._viewer

        def exec_(_self):
            settings.set_toolbar_icon_size(48)
            return 1

        monkeypatch.setattr(SettingsDialog, "exec", exec_)
        window._on_settings()
        assert viewer._confirm_btn.iconSize() == QSize(48, 48)
        assert viewer._zoom_buttons[0].iconSize() == QSize(48, 48)

    def test_on_settings_applies_button_icon_size(self, window, monkeypatch, tmp_path):
        from PIL import Image
        from PySide6.QtCore import QSize

        from pbrenamer import settings
        from pbrenamer.ui.settings_dialog import SettingsDialog

        path = tmp_path / "a.png"
        Image.new("RGB", (4, 4)).save(path)
        window._file_actions.show_in_viewer(str(path))
        viewer = window._file_actions._viewer
        viewer_size = viewer._confirm_btn.iconSize()
        default = window._ui.btnUndo.iconSize()

        def exec_(_self):
            settings.set_button_icon_size(32)
            return 1

        monkeypatch.setattr(SettingsDialog, "exec", exec_)
        window._on_settings()
        for button in (
            window._ui.btnUndo,
            window._ui.btnSearchAdd,
            window._schema.btnBrowse,
            window._schema.btnShowDest,
        ):
            assert button.iconSize() == QSize(32, 32)
        assert viewer._confirm_btn.iconSize() == viewer_size

        def exec_system(_self):
            settings.set_button_icon_size(0)
            return 1

        monkeypatch.setattr(SettingsDialog, "exec", exec_system)
        window._on_settings()
        assert window._ui.btnUndo.iconSize() == default

    def test_on_settings_refreshes_preview_when_normalize_mode(
        self, window, monkeypatch, tmp_path
    ):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        (tmp_path / "hello.jpeg").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.chkAutoPreview.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("normalize")
        )
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("hello")
        window._ui.cmbPatternDest.setCurrentText("world")

        def _add_mapping(self):
            set_extension_normalization([("jpeg", "jpg")])

        monkeypatch.setattr(SettingsDialog, "exec", _add_mapping)
        window._on_settings()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == "world.jpg"

    @staticmethod
    def _write_tables(text):
        from pbrenamer import settings

        path = settings.conversion_tables_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_invalid_conversion_tables_warned(self, window, monkeypatch):
        path = self._write_tables("{")
        shown = []
        monkeypatch.setattr(QMessageBox, "warning", lambda *a: shown.append(a))
        window._check_conversion_tables()
        assert len(shown) == 1
        assert str(path) in shown[0][2] and "Invalid JSON" in shown[0][2]

    def test_valid_conversion_tables_not_warned(self, window, monkeypatch):
        self._write_tables("{}")
        shown = []
        monkeypatch.setattr(QMessageBox, "warning", lambda *a: shown.append(a))
        window._check_conversion_tables()
        assert shown == []

    @pytest.mark.parametrize(
        ("answer", "opened"),
        [
            (QMessageBox.StandardButton.No, False),
            (QMessageBox.StandardButton.Yes, True),
        ],
    )
    def test_editing_invalid_conversion_tables_asks(
        self, window, monkeypatch, answer, opened
    ):
        from pbrenamer.ui.conversion_dialog import ConversionDialog

        self._write_tables("{")
        questions = []

        def _warning(*args):
            questions.append(args[2])
            return answer

        monkeypatch.setattr(QMessageBox, "warning", _warning)
        execs = []
        monkeypatch.setattr(ConversionDialog, "exec", lambda self: execs.append(1))
        window._on_conversion_tables()
        assert "conversion_tables.json.bak" in questions[0]
        assert "Nothing could be read" in questions[0]
        assert bool(execs) == opened

    def test_editing_partly_readable_tables_explains(self, window, monkeypatch):
        from pbrenamer.ui.conversion_dialog import ConversionDialog

        self._write_tables('{"t": {"lookup_table": {"a": "1", "A": "2"}}}')
        questions = []

        def _warning(*args):
            questions.append(args[2])
            return QMessageBox.StandardButton.No

        monkeypatch.setattr(QMessageBox, "warning", _warning)
        monkeypatch.setattr(ConversionDialog, "exec", lambda self: 0)
        window._on_conversion_tables()
        assert "what could be read" in questions[0]

    def test_on_conversion_tables_revalidates(self, window, monkeypatch):
        from pbrenamer import settings
        from pbrenamer.core.conversion import ConversionTable
        from pbrenamer.ui.conversion_dialog import ConversionDialog

        window._ui.cmbPatternSearch.setCurrentText("a")
        window._ui.cmbPatternDest.setCurrentText("{0:%t%}")
        assert not window._ui.btnReplaceAdd.isEnabled()

        def _define_table(self):
            settings.set_conversion_tables({"t": ConversionTable()})
            return 1

        monkeypatch.setattr(ConversionDialog, "exec", _define_table)
        window._on_conversion_tables()
        assert window._ui.btnReplaceAdd.isEnabled()

    def test_on_sidecar_files(self, window, monkeypatch):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        monkeypatch.setattr(SidecarDialog, "exec", lambda self: 0)
        window._on_sidecar_files()

    def test_on_sidecar_files_reloads_when_sidecar_mode_active(
        self, window, monkeypatch, tmp_path
    ):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        (tmp_path / "img.jpg").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        monkeypatch.setattr(SidecarDialog, "exec", lambda self: 0)
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._on_sidecar_files()
        assert called

    def test_on_about(self, window, monkeypatch):
        from pbrenamer.ui.about_dialog import AboutDialog

        monkeypatch.setattr(AboutDialog, "exec", lambda self: 0)
        window._on_about()


class TestUserGuide:
    def test_opens_url_in_interface_language(self, window, monkeypatch):
        opened = []
        monkeypatch.setattr(_mwmod.i18n, "current_language", lambda: "fr")
        monkeypatch.setattr(
            _mwmod.QDesktopServices, "openUrl", lambda url: opened.append(url)
        )
        window._ui.actionUserGuide.trigger()
        assert [u.toString() for u in opened] == [
            "https://pbrenamer.readthedocs.io/fr/latest/user_guide.html"
        ]


class TestKeyboardHelp:
    def test_f1_in_help_menu(self, window):
        action = window._ui.actionKeyboardHelp
        assert action.shortcut().toString() == "F1"
        menus = window.menuBar().findChildren(QMenu)
        assert any(action in m.actions() for m in menus if m.title() == "Help")

    def test_opens_non_modal_and_is_reused(self, window, qtbot):
        window._ui.actionKeyboardHelp.trigger()
        dlg = window._keyboard_help
        qtbot.waitUntil(dlg.isVisible)
        assert not dlg.isModal()
        dlg.close()
        window._ui.actionKeyboardHelp.trigger()
        assert window._keyboard_help is dlg
        assert dlg.isVisible()
        dlg.close()

    def test_content_lists_both_windows(self):
        from pbrenamer.ui.keyboard_help import keyboard_html

        html = keyboard_html()
        for text in (
            "Main window",
            "Image viewer",
            "F1",
            "F2",
            "Rename as shown in the Preview column",
            "Ctrl+R",
            "Preview the new names",
            "Fit window",
            "Show / hide the metadata",
            "Open the sidecar file",
            "Copy the files and their sidecars",
            "Zoom out centered on point",
        ):
            assert text in html


# ---------------------------------------------------------------------------
# Shortcuts menu  (lines 991-1041)
# ---------------------------------------------------------------------------


class TestShortcutsMenu:
    def test_build_shortcuts_menu_empty(self, window, monkeypatch):
        monkeypatch.setattr("pbrenamer.ui.main_window.system_bookmarks", lambda: [])
        window._build_shortcuts_menu()
        # Should have at least the separator + edit shortcuts action
        menu = window._ui.menuShortcuts
        assert any(a is window._ui.actionEditShortcuts for a in menu.actions())

    def test_build_shortcuts_menu_with_entries(self, window, monkeypatch):
        home = os.path.expanduser("~")
        monkeypatch.setattr("pbrenamer.ui.main_window.system_bookmarks", lambda: [])
        set_shortcuts([("Home", home)])
        window._build_shortcuts_menu()
        menu = window._ui.menuShortcuts
        tips = [a.statusTip() for a in menu.actions() if not a.isSeparator()]
        assert home in tips

    def test_build_shortcuts_menu_with_sys_bookmarks(self, window, monkeypatch):
        home = os.path.expanduser("~")
        monkeypatch.setattr(
            "pbrenamer.ui.main_window.system_bookmarks", lambda: [("Home", home)]
        )
        window._build_shortcuts_menu()
        menu = window._ui.menuShortcuts
        tips = [a.statusTip() for a in menu.actions() if not a.isSeparator()]
        assert home in tips

    def test_on_shortcut_valid_dir(self, window, tmp_path, monkeypatch):
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._on_shortcut(str(tmp_path))
        assert window._files.current_dir == str(tmp_path)
        assert called

    def test_on_shortcut_reloads_only_once(self, window, tmp_path, monkeypatch):
        # _navigate_to()'s setCurrentIndex() synchronously fires
        # selectionChanged -> _on_directory_selected(); _current_dir must
        # already equal the target path at that point so its same-path guard
        # swallows the redundant call, leaving only the explicit reload here.
        called = []
        monkeypatch.setattr(window._files, "reload", lambda: called.append(1))
        window._on_shortcut(str(tmp_path))
        assert len(called) == 1

    def test_on_shortcut_nonexistent_noop(self, window):
        original = window._files.current_dir
        window._on_shortcut("/nonexistent/xyz/abc")
        assert window._files.current_dir == original

    def test_on_tree_context_menu_early_return(self, window, monkeypatch):
        # Line 1023: path is not a directory → early return before menu is shown.
        from PySide6.QtCore import QModelIndex, QPoint

        monkeypatch.setattr(
            window._ui.treeDirectory, "indexAt", lambda pos: QModelIndex()
        )
        window._files.current_dir = "/nonexistent/not_a_dir_xyz"
        window._on_tree_context_menu(QPoint(0, 0))  # early return, no menu

    def test_on_tree_context_menu_no_current_dir(self, window):
        window._files.current_dir = None
        window._on_tree_context_menu(window._ui.treeDirectory.pos())

    def test_on_tree_context_menu_shows_menu(self, window, tmp_path):
        window._files.current_dir = str(tmp_path)
        window._on_tree_context_menu(window._ui.treeDirectory.pos())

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
            monkeypatch.setattr(_mwmod, target, called.append)
        else:
            monkeypatch.setattr(window, target, called.append)
        window._on_tree_context_menu(window._ui.treeDirectory.pos())
        assert called == [str(tmp_path)]
        open_text = mock_qmenu.addAction.call_args_list[0].args[1]
        assert open_text.endswith("\tCtrl+Enter")

    def _ask_name(self, monkeypatch, name, ok=True):
        monkeypatch.setattr(
            _mwmod.QInputDialog, "getText", staticmethod(lambda *a, **k: (name, ok))
        )

    def _warnings(self, monkeypatch):
        shown = []
        monkeypatch.setattr(
            _mwmod.QMessageBox,
            "warning",
            staticmethod(lambda *a, **k: shown.append(a[2])),
        )
        return shown

    def test_create_folder(self, window, tmp_path, monkeypatch):
        self._ask_name(monkeypatch, "  New one ")
        shown = self._warnings(monkeypatch)
        window._create_folder(str(tmp_path))
        assert (tmp_path / "New one").is_dir()
        assert shown == []
        assert "New one" in window.statusBar().currentMessage()

    @pytest.mark.parametrize(("name", "ok"), [("x", False), ("   ", True)])
    def test_create_folder_cancelled(self, window, tmp_path, monkeypatch, name, ok):
        self._ask_name(monkeypatch, name, ok)
        window._create_folder(str(tmp_path))
        assert list(tmp_path.iterdir()) == []

    @pytest.mark.parametrize("name", [".", "..", "a/b"])
    def test_create_folder_invalid(self, window, tmp_path, monkeypatch, name):
        self._ask_name(monkeypatch, name)
        shown = self._warnings(monkeypatch)
        window._create_folder(str(tmp_path))
        assert "Invalid folder name" in shown[0]
        assert list(tmp_path.iterdir()) == []

    def test_create_folder_exists(self, window, tmp_path, monkeypatch):
        (tmp_path / "dup").mkdir()
        self._ask_name(monkeypatch, "dup")
        shown = self._warnings(monkeypatch)
        window._create_folder(str(tmp_path))
        assert shown == ["“dup” already exists."]

    def test_create_folder_os_error(self, window, tmp_path, monkeypatch):
        self._ask_name(monkeypatch, "x")
        shown = self._warnings(monkeypatch)
        window._create_folder(str(tmp_path / "missing"))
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
        window._add_shortcut(str(tmp_path))
        assert proposed == [tmp_path.name]
        assert (tmp_path.name, str(tmp_path)) in get_shortcuts()

    def test_add_shortcut_renamed(self, window, tmp_path, monkeypatch):
        self._shortcut_name(monkeypatch, "  Photos  ")
        window._add_shortcut(str(tmp_path))
        assert ("Photos", str(tmp_path)) in get_shortcuts()

    @pytest.mark.parametrize(("answer", "ok"), [("X", False), ("  ", True)])
    def test_add_shortcut_cancelled_or_empty(
        self, window, tmp_path, monkeypatch, answer, ok
    ):
        self._shortcut_name(monkeypatch, answer, ok)
        window._add_shortcut(str(tmp_path))
        assert get_shortcuts() == []

    def test_add_shortcut_duplicate_not_asked(self, window, tmp_path, monkeypatch):
        proposed = self._shortcut_name(monkeypatch, None)
        window._add_shortcut(str(tmp_path))
        window._add_shortcut(str(tmp_path))
        assert len(proposed) == 1
        assert sum(1 for _, p in get_shortcuts() if p == str(tmp_path)) == 1

    def test_add_shortcut_root_proposes_path(self, window, monkeypatch):
        # os.path.basename("/") = "" → the path itself is proposed
        proposed = self._shortcut_name(monkeypatch, None)
        window._add_shortcut("/")
        assert proposed == ["/"]

    def test_on_edit_shortcuts(self, window, monkeypatch):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        monkeypatch.setattr(ShortcutsDialog, "exec", lambda self: 0)
        window._on_edit_shortcuts()


# ---------------------------------------------------------------------------
# File info window  (lines 1045-1080)
# ---------------------------------------------------------------------------


class TestFileInfoWindow:
    def test_on_file_info_creates_window(self, window):
        window._files.show_file_info()
        assert window._files._file_info is not None

    def test_on_file_info_reuses_existing(self, window):
        window._files.show_file_info()
        first = window._files._file_info
        window._files.show_file_info()
        assert window._files._file_info is first

    def test_on_file_selection_changed_no_info(self, window):
        assert window._files._file_info is None
        window._files._on_selection_changed()  # no crash

    def test_on_file_selection_changed_hidden_no_refresh(self, window, monkeypatch):
        window._files.show_file_info()
        window._files._file_info.hide()
        called = []
        monkeypatch.setattr(
            window._files, "_refresh_file_info", lambda: called.append(1)
        )
        window._files._on_selection_changed()
        assert not called

    def test_on_file_selection_changed_visible_refreshes(self, window, monkeypatch):
        window._files.show_file_info()
        monkeypatch.setattr(window._files._file_info, "isVisible", lambda: True)
        called = []
        monkeypatch.setattr(
            window._files, "_refresh_file_info", lambda: called.append(1)
        )
        window._files._on_selection_changed()
        assert called

    def test_on_file_selection_changed_auto_preview_refreshes(
        self, window, monkeypatch
    ):
        window._ui.chkAutoPreview.setChecked(True)
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        window._files._on_selection_changed()
        assert called

    def test_on_file_selection_changed_no_auto_preview_no_refresh(
        self, window, monkeypatch
    ):
        window._ui.chkAutoPreview.setChecked(False)
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        window._files._on_selection_changed()
        assert not called

    def test_refresh_file_info_no_window_noop(self, window):
        window._files._refresh_file_info()  # no crash

    def test_refresh_file_info_no_selection(self, window, tmp_path):
        (tmp_path / "f.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._files.show_file_info()
        window._ui.tblFiles.clearSelection()
        window._files._refresh_file_info()

    def test_refresh_file_info_single_selection(self, window, tmp_path):
        f = tmp_path / "file.txt"
        f.write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._files.show_file_info()
        window._ui.tblFiles.setCurrentItem(window._ui.tblFiles.topLevelItem(0))
        window._files._refresh_file_info()

    def test_refresh_file_info_multi_selection(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._files.show_file_info()
        from PySide6.QtWidgets import QAbstractItemView

        window._ui.tblFiles.setSelectionMode(
            QAbstractItemView.SelectionMode.MultiSelection
        )
        for i in range(window._ui.tblFiles.topLevelItemCount()):
            window._ui.tblFiles.topLevelItem(i).setSelected(True)
        window._files._refresh_file_info()
        window._ui.tblFiles.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

    def test_on_file_double_clicked(self, window, tmp_path, monkeypatch):
        from PySide6.QtGui import QDesktopServices

        f = tmp_path / "file.txt"
        f.write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = window._ui.tblFiles.topLevelItem(0)
        called = []
        monkeypatch.setattr(
            QDesktopServices, "openUrl", staticmethod(lambda url: called.append(url))
        )
        window._files._on_item_double_clicked(item, 0)
        assert called

    def test_refresh_file_info_item_without_path(self, window, tmp_path):
        # Line 1068: selected item exists but its UserRole data is None/empty
        # → show_empty() is called.
        window._files.show_file_info()
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        # Manually add an item whose UserRole data is None
        from PySide6.QtWidgets import QTreeWidgetItem

        ghost_item = QTreeWidgetItem(["ghost", ""])
        ghost_item.setData(0, Qt.ItemDataRole.UserRole, None)
        window._ui.tblFiles.addTopLevelItem(ghost_item)
        window._ui.tblFiles.setCurrentItem(ghost_item)
        window._files._refresh_file_info()  # path is None → show_empty()

    def test_on_files_context_menu(self, window, monkeypatch):
        from pbrenamer.ui import file_list

        shown = []
        monkeypatch.setattr(file_list, "_exec_menu", lambda m, p: shown.append(m))
        window._files._on_context_menu(window._ui.tblFiles.pos())
        assert shown == [window._ui.menuContext]


# ---------------------------------------------------------------------------
# Helpers shared by TestOnPreview and TestRefreshConflicts
# ---------------------------------------------------------------------------


def _set_preview(item, text: str, is_error: bool = False) -> None:
    """Set the preview column text and error flag on a tblFiles item."""
    item.setText(1, text)
    item.setData(1, Qt.ItemDataRole.UserRole, is_error)


def _item_color(item) -> str:
    """Return the hex color of the preview column foreground brush."""
    return item.foreground(1).color().name()


# ---------------------------------------------------------------------------
# _on_preview  (lines 492-606)
# ---------------------------------------------------------------------------


class TestOnPreview:
    # ── Early-return guards ──────────────────────────────────────────────────

    def test_guard_no_current_dir(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = None
        window._ui.cmbPatternSearch.setCurrentText("a")
        window._on_preview()  # returns before accessing tblFiles

    def test_guard_no_search(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.cmbPatternSearch.setCurrentText("")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == ""

    def test_guard_invalid_regex(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radRegex.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("[invalid")
        window._ui.cmbPatternDest.setCurrentText("x")
        window._on_preview()  # _validate_search_input returns False → return
        assert window._ui.tblFiles.topLevelItem(0).text(1) == ""

    def test_guard_invalid_replace(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{bad{")
        window._on_preview()  # _validate_replace_input returns False → return
        assert window._ui.tblFiles.topLevelItem(0).text(1) == ""

    # ── Non-newnum branch ────────────────────────────────────────────────────

    def test_plain_rename_no_match_empty_preview(self, window, tmp_path):
        (tmp_path / "hello.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("nomatch")
        window._ui.cmbPatternDest.setCurrentText("world")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == ""

    def test_plain_rename_success_modify_extension(self, window, tmp_path):
        (tmp_path / "hello.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("modify")
        )
        window._ui.cmbPatternSearch.setCurrentText("hello.txt")
        window._ui.cmbPatternDest.setCurrentText("world.txt")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == "world.txt"

    def test_plain_rename_success_keep_ext(self, window, tmp_path):
        (tmp_path / "hello.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("hello")
        window._ui.cmbPatternDest.setCurrentText("world")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == "world.txt"

    def test_plain_rename_lowercase_extension(self, window, tmp_path):
        (tmp_path / "hello.JPG").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("lower")
        )
        window._ui.cmbPatternSearch.setCurrentText("hello")
        window._ui.cmbPatternDest.setCurrentText("world")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == "world.jpg"

    def test_plain_rename_uppercase_extension(self, window, tmp_path):
        (tmp_path / "hello.jpg").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("upper")
        )
        window._ui.cmbPatternSearch.setCurrentText("hello")
        window._ui.cmbPatternDest.setCurrentText("world")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == "world.JPG"

    def test_plain_rename_normalize_extension_hit(self, window, tmp_path):
        set_extension_normalization([("jpeg", "jpg")])
        (tmp_path / "hello.jpeg").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("normalize")
        )
        window._ui.cmbPatternSearch.setCurrentText("hello")
        window._ui.cmbPatternDest.setCurrentText("world")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == "world.jpg"

    def test_plain_rename_normalize_extension_miss_unchanged(self, window, tmp_path):
        set_extension_normalization([("jpeg", "jpg")])
        (tmp_path / "hello.png").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("normalize")
        )
        window._ui.cmbPatternSearch.setCurrentText("hello")
        window._ui.cmbPatternDest.setCurrentText("world")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == "world.png"

    def test_field_error_non_newnum(self, window, tmp_path, monkeypatch):
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{0}")

        def _raise(*a, **kw):
            raise _repl.FieldResolutionError("artist")

        monkeypatch.setattr(_planmod, "_apply_rule", _raise)
        window._on_preview()
        item = window._ui.tblFiles.topLevelItem(0)
        assert "artist" in item.text(1)
        # The error flag is set so _refresh_conflicts colours it
        assert item.data(1, Qt.ItemDataRole.UserRole) is True

    def test_field_error_no_matching_namespace(self, window, tmp_path, monkeypatch):
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{im:Make}{vi:encodeddate}")

        def _raise(*a, **kw):
            raise _repl.FieldResolutionError(
                "im:Make", namespaces=frozenset({"im:", "vi:"})
            )

        monkeypatch.setattr(_planmod, "_apply_rule", _raise)
        window._on_preview()
        item = window._ui.tblFiles.topLevelItem(0)
        # The message names both namespaces, not just the first field —
        # a single-field message would misleadingly point at "im:Make" alone.
        assert "im" in item.text(1)
        assert "vi" in item.text(1)
        assert "Make" not in item.text(1)
        assert item.data(1, Qt.ItemDataRole.UserRole) is True

    # ── newnum branch ────────────────────────────────────────────────────────

    def test_newnum_basic(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{newnum}")
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == "1.txt"

    @pytest.mark.parametrize(
        ("replace", "expected"),
        [
            ("{dest}/{0}", "no destination"),
            ("x{dest}/{0}", "must start"),
            ("../{0}", "invalid path"),
        ],
    )
    def test_target_path_errors(self, window, tmp_path, replace, expected):
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("{X}")
        window._ui.cmbPatternDest.setCurrentText(replace)
        window._on_preview()
        item = window._ui.tblFiles.topLevelItem(0)
        assert expected in item.text(1)
        assert item.data(1, Qt.ItemDataRole.UserRole) is True

    def test_absolute_path_error(self, window, tmp_path):
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("file")
        window._ui.cmbPatternDest.setCurrentText("/abs")
        window._on_preview()
        assert "absolute" in window._ui.tblFiles.topLevelItem(0).text(1)

    def test_newnum_raw_is_none(self, window, tmp_path, monkeypatch):
        # the rule does not apply (no match) → no preview
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{newnum}")
        monkeypatch.setattr(_planmod, "_apply_rule", lambda *a, **kw: None)
        window._on_preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == ""

    def test_newnum_collision_loop(self, window, tmp_path):
        # "1.txt" already exists on disk → a.txt's first candidate ("1.txt") collides →
        # loop increments k → a.txt gets "2.txt"
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "1.txt").write_text("existing")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item_a = _find_item(window, str(tmp_path / "a.txt"))
        item_1 = _find_item(window, str(tmp_path / "1.txt"))
        # Select only a.txt so 1.txt is not in active_items
        window._ui.tblFiles.clearSelection()
        item_a.setSelected(True)
        window._ui.radPattern.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{newnum}")
        window._on_preview()
        assert item_a.text(1) == "2.txt"
        _ = item_1  # referenced to avoid lint warning

    def test_newnum_field_error(self, window, tmp_path, monkeypatch):
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{newnum}")

        def _raise(*a, **kw):
            raise _repl.FieldResolutionError("artist")

        monkeypatch.setattr(_planmod, "_apply_rule", _raise)
        window._on_preview()
        item = window._ui.tblFiles.topLevelItem(0)
        assert "artist" in item.text(1)
        assert item.data(1, Qt.ItemDataRole.UserRole) is True

    def test_multiple_files_sequential_newnum(self, window, tmp_path):
        # Two files → 1.txt and 2.txt
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{newnum}")
        window._on_preview()
        previews = {
            window._ui.tblFiles.topLevelItem(i).text(1)
            for i in range(window._ui.tblFiles.topLevelItemCount())
        }
        assert {"1.txt", "2.txt"} == previews


# ---------------------------------------------------------------------------
# Sidecar files
# ---------------------------------------------------------------------------


class TestSidecarModeGating:
    def test_enabled_under_every_extension_mode(self, window):
        window._ui.chkSidecarMode.setChecked(True)
        for mode in ("keep", "lower", "upper", "normalize", "modify"):
            window._ui.cmbExtensionMode.setCurrentIndex(
                window._ui.cmbExtensionMode.findData(mode)
            )
            assert window._ui.chkSidecarMode.isEnabled()
            assert window._files.sidecar_mode_active() is True

    def test_extension_mode_change_previews_when_checked_and_auto_preview(
        self, window, monkeypatch
    ):
        window._ui.chkSidecarMode.setChecked(True)
        window._ui.chkAutoPreview.setChecked(True)
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("normalize")
        )
        assert called
        window._ui.chkAutoPreview.setChecked(False)

    def test_extension_mode_change_previews_when_unchecked_and_auto_preview(
        self, window, monkeypatch
    ):
        window._ui.chkAutoPreview.setChecked(True)
        called = []
        monkeypatch.setattr(window, "_on_preview", lambda: called.append(1))
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("lower")
        )
        assert called
        window._ui.chkAutoPreview.setChecked(False)


class TestSidecarGroupingAndColoring:
    def test_sidecar_row_colored_and_grouped(self, window, tmp_path):
        (tmp_path / "img.jpg").write_text("x")
        (tmp_path / "img.xmp").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        sidecar_item = _find_item(window, str(tmp_path / "img.xmp"))
        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        assert sidecar_item.foreground(0).color() == _flmod._SIDECAR_COLOR
        assert base_item.foreground(0).color() != _flmod._SIDECAR_COLOR
        assert window._files._sidecar_result.sidecar_of[
            str(tmp_path / "img.xmp")
        ] == str(tmp_path / "img.jpg")

    def test_ambiguous_same_category_shows_error_and_disables_rename(
        self, window, tmp_path
    ):
        set_sidecar_suffixes("image", ["xml"])
        (tmp_path / "xxx.xml").write_text("x")
        (tmp_path / "xxx.jpg").write_text("x")
        (tmp_path / "xxx.png").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        for name in ("xxx.xml", "xxx.jpg", "xxx.png"):
            item = _find_item(window, str(tmp_path / name))
            assert item.foreground(0).color() == _flmod._ERROR_COLOR
            assert item.text(1) != ""
            assert item.data(1, Qt.ItemDataRole.UserRole) is True
        assert not window._ui.btnRename.isEnabled()

    def test_ambiguous_error_does_not_block_unrelated_selection(self, window, tmp_path):
        # A sidecar ambiguous between xxx.jpg/xxx.png must not disable Rename
        # for an unrelated file the user actually selected.
        set_sidecar_suffixes("image", ["xml"])
        (tmp_path / "xxx.xml").write_text("x")
        (tmp_path / "xxx.jpg").write_text("x")
        (tmp_path / "xxx.png").write_text("x")
        (tmp_path / "yyy.jpg").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()

        yyy_item = _find_item(window, str(tmp_path / "yyy.jpg"))
        yyy_item.setSelected(True)
        window._files._on_selection_changed()

        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("yyy")
        window._ui.cmbPatternDest.setCurrentText("zzz")
        window._on_preview()

        assert yyy_item.text(1) == "zzz.jpg"
        for name in ("xxx.xml", "xxx.jpg", "xxx.png"):
            item = _find_item(window, str(tmp_path / name))
            assert item.text(1) == ""
            assert item.foreground(0).color() == _flmod._ERROR_COLOR
        assert window._ui.btnRename.isEnabled()

    def test_ambiguous_cross_category_shows_error(self, window, tmp_path):
        set_sidecar_suffixes("image", ["xml"])
        set_sidecar_suffixes("video", ["xml"])
        (tmp_path / "xxx.xml").write_text("x")
        (tmp_path / "xxx.png").write_text("x")
        (tmp_path / "xxx.avi").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        for name in ("xxx.xml", "xxx.png", "xxx.avi"):
            item = _find_item(window, str(tmp_path / name))
            assert item.foreground(0).color() == _flmod._ERROR_COLOR

    def test_suffix_scoped_to_one_category_is_not_ambiguous(self, window, tmp_path):
        set_sidecar_suffixes("image", ["xml"])
        (tmp_path / "xxx.xml").write_text("x")
        (tmp_path / "xxx.png").write_text("x")
        (tmp_path / "xxx.avi").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        xml_item = _find_item(window, str(tmp_path / "xxx.xml"))
        avi_item = _find_item(window, str(tmp_path / "xxx.avi"))
        assert xml_item.foreground(0).color() == _flmod._SIDECAR_COLOR
        assert avi_item.foreground(0).color() != _flmod._ERROR_COLOR
        assert window._files._sidecar_result.sidecar_of[
            str(tmp_path / "xxx.xml")
        ] == str(tmp_path / "xxx.png")

    def test_errors_visible_before_preview_is_run(self, window, tmp_path):
        set_sidecar_suffixes("image", ["xml"])
        (tmp_path / "xxx.xml").write_text("x")
        (tmp_path / "xxx.jpg").write_text("x")
        (tmp_path / "xxx.png").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        item = _find_item(window, str(tmp_path / "xxx.xml"))
        assert item.text(1) != ""

    def test_mode_off_no_coloring_no_grouping(self, window, tmp_path):
        (tmp_path / "img.jpg").write_text("x")
        (tmp_path / "img.xmp").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        assert window._files._sidecar_result is None
        item = _find_item(window, str(tmp_path / "img.xmp"))
        assert item.foreground(0).color() != _flmod._SIDECAR_COLOR


class TestSidecarSelectionLinking:
    def _setup_group(self, window, tmp_path):
        # Explicit suffixes, independent of whatever the current defaults
        # are, so this test doesn't break if the default lists change.
        set_sidecar_suffixes("image", ["xmp", "info.json"])
        (tmp_path / "img.jpg").write_text("x")
        (tmp_path / "img.xmp").write_text("x")
        (tmp_path / "img.info.json").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()

    def test_selecting_base_selects_sidecars(self, window, tmp_path):
        self._setup_group(window, tmp_path)
        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        base_item.setSelected(True)
        window._files._on_selection_changed()
        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert selected_paths == {
            str(tmp_path / "img.jpg"),
            str(tmp_path / "img.xmp"),
            str(tmp_path / "img.info.json"),
        }

    def test_selecting_sidecar_selects_base_and_siblings(self, window, tmp_path):
        self._setup_group(window, tmp_path)
        side_item = _find_item(window, str(tmp_path / "img.xmp"))
        side_item.setSelected(True)
        window._files._on_selection_changed()
        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert selected_paths == {
            str(tmp_path / "img.jpg"),
            str(tmp_path / "img.xmp"),
            str(tmp_path / "img.info.json"),
        }

    def test_mode_off_no_selection_linking(self, window, tmp_path):
        (tmp_path / "img.jpg").write_text("x")
        (tmp_path / "img.xmp").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        base_item.setSelected(True)
        window._files._on_selection_changed()
        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert selected_paths == {str(tmp_path / "img.jpg")}

    @staticmethod
    def _arrow(window, key) -> str:
        from PySide6.QtTest import QTest

        QTest.keyClick(window._ui.tblFiles, key)
        return window._ui.tblFiles.currentItem().data(0, Qt.ItemDataRole.UserRole)

    def test_arrow_keys_skip_sidecars(self, window, tmp_path):
        self._setup_group(window, tmp_path)
        (tmp_path / "next.jpg").write_text("x")
        (tmp_path / "next.xmp").write_text("x")
        window._files.reload()
        tree = window._ui.tblFiles
        tree.setCurrentItem(_find_item(window, str(tmp_path / "img.jpg")))
        assert self._arrow(window, Qt.Key.Key_Down) == str(tmp_path / "next.jpg")
        # Nothing further down: stay on the last base file.
        assert self._arrow(window, Qt.Key.Key_Down) == str(tmp_path / "next.jpg")
        assert self._arrow(window, Qt.Key.Key_Up) == str(tmp_path / "img.jpg")
        selected = {i.data(0, Qt.ItemDataRole.UserRole) for i in tree.selectedItems()}
        assert selected == {
            str(tmp_path / "img.jpg"),
            str(tmp_path / "img.xmp"),
            str(tmp_path / "img.info.json"),
        }

    def test_arrow_keys_visit_sidecars_without_sidecar_mode(self, window, tmp_path):
        self._setup_group(window, tmp_path)
        window._ui.chkSidecarMode.setChecked(False)
        tree = window._ui.tblFiles
        tree.setCurrentItem(tree.topLevelItem(0))
        self._arrow(window, Qt.Key.Key_Down)
        assert tree.currentItem() is tree.topLevelItem(1)

    def test_linking_flag_reset_after_call(self, window, tmp_path):
        self._setup_group(window, tmp_path)
        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        base_item.setSelected(True)
        window._files._on_selection_changed()
        assert window._files._linking_selection is False

    def test_already_full_selection_is_noop(self, window, tmp_path):
        self._setup_group(window, tmp_path)
        for name in ("img.jpg", "img.xmp", "img.info.json"):
            _find_item(window, str(tmp_path / name)).setSelected(True)
        window._files._on_selection_changed()
        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert len(selected_paths) == 3

    @staticmethod
    def _simulate_ctrl_held(monkeypatch):
        # _link_group_selection reads the live modifier state to tell a
        # Ctrl+click toggle apart from a plain click/Shift range-select,
        # which always replaces the whole selection.
        monkeypatch.setattr(
            _flmod.QApplication,
            "keyboardModifiers",
            staticmethod(lambda: Qt.KeyboardModifier.ControlModifier),
        )

    def test_ctrl_click_toggling_off_sidecar_deselects_whole_group(
        self, window, tmp_path, monkeypatch
    ):
        self._setup_group(window, tmp_path)
        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        base_item.setSelected(True)
        window._files._on_selection_changed()  # whole group gets selected

        # Simulate a Ctrl+click toggling one already-selected sidecar off.
        self._simulate_ctrl_held(monkeypatch)
        side_item = _find_item(window, str(tmp_path / "img.xmp"))
        side_item.setSelected(False)
        window._files._on_selection_changed()

        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert selected_paths == set()

    def test_ctrl_click_toggling_off_base_deselects_whole_group(
        self, window, tmp_path, monkeypatch
    ):
        self._setup_group(window, tmp_path)
        side_item = _find_item(window, str(tmp_path / "img.xmp"))
        side_item.setSelected(True)
        window._files._on_selection_changed()  # whole group gets selected

        self._simulate_ctrl_held(monkeypatch)
        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        base_item.setSelected(False)
        window._files._on_selection_changed()

        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert selected_paths == set()

    def test_ctrl_click_toggling_off_unrelated_file_only_deselects_it(
        self, window, tmp_path, monkeypatch
    ):
        self._setup_group(window, tmp_path)
        (tmp_path / "solo.txt").write_text("x")
        window._files.reload()

        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        base_item.setSelected(True)
        window._files._on_selection_changed()  # whole group selected
        solo_item = _find_item(window, str(tmp_path / "solo.txt"))
        solo_item.setSelected(True)
        window._files._on_selection_changed()  # solo file added on top

        # Ctrl+click toggling the unrelated solo file back off.
        self._simulate_ctrl_held(monkeypatch)
        solo_item.setSelected(False)
        window._files._on_selection_changed()

        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert selected_paths == {
            str(tmp_path / "img.jpg"),
            str(tmp_path / "img.xmp"),
            str(tmp_path / "img.info.json"),
        }

    def test_ctrl_click_selecting_new_group_member_adds_whole_group(
        self, window, tmp_path, monkeypatch
    ):
        self._setup_group(window, tmp_path)
        (tmp_path / "solo.txt").write_text("x")
        window._files.reload()

        solo_item = _find_item(window, str(tmp_path / "solo.txt"))
        solo_item.setSelected(True)
        window._files._on_selection_changed()  # solo alone selected

        # Ctrl+click adding a group member on top of the existing selection.
        self._simulate_ctrl_held(monkeypatch)
        side_item = _find_item(window, str(tmp_path / "img.xmp"))
        side_item.setSelected(True)
        window._files._on_selection_changed()

        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert selected_paths == {
            str(tmp_path / "solo.txt"),
            str(tmp_path / "img.jpg"),
            str(tmp_path / "img.xmp"),
            str(tmp_path / "img.info.json"),
        }

    def test_reclicking_selected_group_member_keeps_group_selected(
        self, window, tmp_path
    ):
        # The reported bug: re-clicking (plain click, no modifier) any file
        # of an already fully-selected group used to deselect the whole
        # group, unlike re-clicking an ungrouped file which just stays
        # selected.
        self._setup_group(window, tmp_path)
        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        base_item.setSelected(True)
        window._files._on_selection_changed()  # whole group selected

        # A plain click on any single member of the group (Qt's own
        # single-click behaviour already replaces the selection with just
        # that one item before our handler ever runs).
        side_item = _find_item(window, str(tmp_path / "img.xmp"))
        window._ui.tblFiles.clearSelection()
        side_item.setSelected(True)
        window._files._on_selection_changed()

        selected_paths = {
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in window._ui.tblFiles.selectedItems()
        }
        assert selected_paths == {
            str(tmp_path / "img.jpg"),
            str(tmp_path / "img.xmp"),
            str(tmp_path / "img.info.json"),
        }

    def test_active_before_any_reload_is_noop(self, window):
        # Sidecar mode checked but no directory has been loaded yet, so
        # self._sidecar_result is still None.
        window._files.current_dir = None
        window._ui.chkSidecarMode.setChecked(True)
        window._files._on_selection_changed()  # no crash, nothing to link

    def test_empty_selection_is_noop(self, window, tmp_path):
        self._setup_group(window, tmp_path)
        window._ui.tblFiles.clearSelection()
        window._files._on_selection_changed()  # no crash, nothing to link


class TestSidecarPreview:
    def test_sidecar_preview_follows_base_stem(self, window, tmp_path):
        (tmp_path / "img.jpg").write_text("x")
        (tmp_path / "img.xmp").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("img")
        window._ui.cmbPatternDest.setCurrentText("photo")
        window._on_preview()
        base_item = _find_item(window, str(tmp_path / "img.jpg"))
        side_item = _find_item(window, str(tmp_path / "img.xmp"))
        assert base_item.text(1) == "photo.jpg"
        assert side_item.text(1) == "photo.xmp"

    def test_sidecar_preview_preserves_verbatim_suffix_case(
        self, window, tmp_path, monkeypatch
    ):
        real_build = _flmod.sidecar.build_sidecar_groups

        def fake_build(files, config, **kwargs):
            return real_build(files, config, is_case_sensitive=lambda _d: False)

        monkeypatch.setattr(_flmod.sidecar, "build_sidecar_groups", fake_build)

        (tmp_path / "img.jpg").write_text("x")
        (tmp_path / "img.XMP").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("img")
        window._ui.cmbPatternDest.setCurrentText("photo")
        window._on_preview()
        side_item = _find_item(window, str(tmp_path / "img.XMP"))
        assert side_item.text(1) == "photo.XMP"

    def test_sidecar_preview_blank_when_base_has_no_preview(self, window, tmp_path):
        (tmp_path / "img.jpg").write_text("x")
        (tmp_path / "img.xmp").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("nomatch")
        window._ui.cmbPatternDest.setCurrentText("x")
        window._on_preview()
        side_item = _find_item(window, str(tmp_path / "img.xmp"))
        assert side_item.text(1) == ""


class TestSidecarRenameEndToEnd:
    def test_group_rename_on_disk_single_undo_batch(self, window, tmp_path):
        (tmp_path / "img.jpg").write_text("x")
        (tmp_path / "img.xmp").write_text("y")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData("keep")
        )
        window._ui.cmbPatternSearch.setCurrentText("img")
        window._ui.cmbPatternDest.setCurrentText("photo")
        window._on_preview()
        window._on_rename()
        assert (tmp_path / "photo.jpg").exists()
        assert (tmp_path / "photo.xmp").exists()
        assert not (tmp_path / "img.jpg").exists()
        assert not (tmp_path / "img.xmp").exists()
        assert len(window._undo) == 1
        window._on_undo()
        assert (tmp_path / "img.jpg").exists()
        assert (tmp_path / "img.xmp").exists()

    @pytest.mark.parametrize(
        ("mode", "search"), [("normalize", "img"), ("modify", "img.jpeg")]
    )
    def test_group_rename_with_rewritten_extension(
        self, window, tmp_path, mode, search
    ):
        set_extension_normalization([("jpeg", "jpg")])
        (tmp_path / "img.jpeg").write_text("x")
        (tmp_path / "img.xmp").write_text("y")
        window._files.current_dir = str(tmp_path)
        window._ui.chkSidecarMode.setChecked(True)
        window._files.reload()
        window._ui.radPlainText.setChecked(True)
        window._ui.cmbExtensionMode.setCurrentIndex(
            window._ui.cmbExtensionMode.findData(mode)
        )
        window._ui.cmbPatternSearch.setCurrentText(search)
        window._ui.cmbPatternDest.setCurrentText(
            "photo" if mode == "normalize" else "photo.jpg"
        )
        window._on_preview()
        window._on_rename()
        assert sorted(p.name for p in tmp_path.iterdir()) == ["photo.jpg", "photo.xmp"]


# ---------------------------------------------------------------------------
# _refresh_conflicts  (lines 608-664)
# ---------------------------------------------------------------------------


class TestRefreshConflicts:
    def test_no_previews_disables_rename(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        # Leave column 1 empty → no previews
        window._ui.btnRename.setEnabled(True)
        window._files.refresh_conflicts()
        assert not window._ui.btnRename.isEnabled()

    def test_all_errors_disables_rename_and_sets_error_color(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = window._ui.tblFiles.topLevelItem(0)
        _set_preview(item, "⚠ artist unavailable", is_error=True)
        window._ui.btnRename.setEnabled(True)
        window._files.refresh_conflicts()
        assert not window._ui.btnRename.isEnabled()
        assert _item_color(item) == "#cc0000"

    def test_no_conflict_enables_rename_with_preview_color(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = _find_item(window, str(tmp_path / "a.txt"))
        _set_preview(item, "renamed.txt")  # doesn't exist on disk → no conflict
        window._files.refresh_conflicts()
        assert window._ui.btnRename.isEnabled()
        assert _item_color(item) == "#0066cc"

    def test_unchanged_name_gives_unchanged_color_and_disables_rename(
        self, window, tmp_path
    ):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = _find_item(window, str(tmp_path / "a.txt"))
        _set_preview(item, "a.txt")  # same as original → unchanged
        window._ui.btnRename.setEnabled(True)
        window._files.refresh_conflicts()
        assert not window._ui.btnRename.isEnabled()
        assert _item_color(item) == "#888888"

    def test_duplicate_target_gives_conflict_color(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item_a = _find_item(window, str(tmp_path / "a.txt"))
        item_b = _find_item(window, str(tmp_path / "b.txt"))
        _set_preview(item_a, "same.txt")
        _set_preview(item_b, "same.txt")
        window._files.refresh_conflicts()
        assert not window._ui.btnRename.isEnabled()
        assert _item_color(item_a) == "#cc0000"
        assert _item_color(item_b) == "#cc0000"

    def test_existing_file_target_gives_conflict_color(self, window, tmp_path):
        # a.txt preview is b.txt, which already exists on disk and is not a.txt
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("existing")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item_a = _find_item(window, str(tmp_path / "a.txt"))
        item_b = _find_item(window, str(tmp_path / "b.txt"))
        _set_preview(item_a, "b.txt")  # target already exists
        # b.txt has no preview → not in active set
        window._files.refresh_conflicts()
        assert not window._ui.btnRename.isEnabled()
        assert _item_color(item_a) == "#cc0000"
        _ = item_b

    def test_field_error_mixed_with_valid_disables_rename(self, window, tmp_path):
        # has_field_error=True blocks rename even when other items have valid previews
        (tmp_path / "a.txt").write_text("x")
        (tmp_path / "b.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item_a = _find_item(window, str(tmp_path / "a.txt"))
        item_b = _find_item(window, str(tmp_path / "b.txt"))
        _set_preview(item_a, "⚠ artist unavailable", is_error=True)
        _set_preview(item_b, "renamed.txt")
        window._files.refresh_conflicts()
        assert not window._ui.btnRename.isEnabled()
        assert _item_color(item_a) == "#cc0000"  # error color
        assert _item_color(item_b) == "#0066cc"  # preview color


# ---------------------------------------------------------------------------
# showEvent / _restore_window_state / _restore_splitters / _on_field_requested
# ---------------------------------------------------------------------------


class TestWindowStateRestore:
    def test_show_event_triggers_restore(self, qtbot, monkeypatch):
        called = []
        w = MainWindow()
        qtbot.addWidget(w)
        monkeypatch.setattr(w, "_restore_window_state", lambda: called.append(True))
        w.show()
        qtbot.waitExposed(w)
        qtbot.wait(50)  # allow QTimer.singleShot(0) to fire
        assert called

    def test_show_event_only_restores_once(self, qtbot, monkeypatch):
        called = []
        w = MainWindow()
        qtbot.addWidget(w)
        monkeypatch.setattr(w, "_restore_window_state", lambda: called.append(True))
        w.show()
        qtbot.waitExposed(w)
        qtbot.wait(50)
        w.hide()
        w.show()
        qtbot.waitExposed(w)
        qtbot.wait(50)
        assert len(called) == 1

    def test_restore_window_state_no_saved_data(self, qtbot):
        w = MainWindow()
        qtbot.addWidget(w)
        ws = MagicMock()
        ws.load.return_value = (None, None, None)
        ws.load_toolbars.return_value = None
        w._window_state = ws
        w._restore_window_state()  # covers "no saved geometry" branch

    def test_restore_splitters_none(self, qtbot):
        w = MainWindow()
        qtbot.addWidget(w)
        w._restore_splitters(None, None)  # covers both "no saved splitter" branches

    def test_restore_window_state_applies_saved_data(self, qtbot, monkeypatch):
        w = MainWindow()
        qtbot.addWidget(w)
        ws = MagicMock()
        ws.load.return_value = ((10, 20, 1000, 700), [200, 800], [300, 400])
        ws.load_toolbars.return_value = None
        w._window_state = ws
        calls = []
        monkeypatch.setattr(w, "move", lambda x, y: calls.append(("move", x, y)))
        monkeypatch.setattr(w, "resize", lambda cw, ch: calls.append(("size", cw, ch)))
        for name in ("splitterMain", "splitterRight"):
            splitter = getattr(w._ui, name)
            monkeypatch.setattr(
                splitter, "setSizes", lambda s, n=name: calls.append((n, s))
            )
        w._restore_window_state()
        assert calls == [
            ("move", 10, 20),
            ("size", 1000, 700),
            ("splitterMain", [200, 800]),
            ("splitterRight", [300, 400]),
        ]

    def test_close_then_reopen_round_trip(self, qtbot):
        """What closeEvent saves, the next window restores."""
        w = MainWindow()
        qtbot.addWidget(w)
        w.resize(1234, 765)
        w.close()
        geo, sm, sr = w._window_state.load()
        assert geo[2:] == (1234, 765)
        assert sm == list(w._ui.splitterMain.sizes())
        assert sr == list(w._ui.splitterRight.sizes())

        w2 = MainWindow()
        qtbot.addWidget(w2)
        w2._restore_window_state()
        assert (w2.width(), w2.height()) == (1234, 765)

    def test_on_field_requested_inserts_into_dest(self, window):
        w = window
        w._ui.cmbPatternDest.lineEdit().clear()
        w._pattern.insert_field("{X}")
        assert "{X}" in w._ui.cmbPatternDest.lineEdit().text()


def _shown_sidecar_filter(window):
    window._ui.actSidecarFilter.setVisible(True)
    return window._ui.cmbSidecarFilter


@pytest.mark.parametrize("which", ["schema_field", "sidecar_filter", "named_saves"])
@pytest.mark.parametrize("typed", ["Par", "PARI"])
def test_editable_combos_do_not_complete_inline(window, qtbot, which, typed):
    """Typing the start of a history entry keeps the typed text, even after
    Enter: no inline completion from the history (case ignored)."""
    from PySide6.QtCore import Qt

    combo = {
        "schema_field": lambda: window._schema._fields[0].combo,
        "sidecar_filter": lambda: _shown_sidecar_filter(window),
        "named_saves": lambda: window._ui.cmbNamedSaves,
    }[which]()
    combo.insertItem(0, "Paris")
    combo.setCurrentIndex(0)
    line_edit = combo.lineEdit()
    line_edit.selectAll()
    qtbot.keyClicks(line_edit, typed)
    assert combo.currentText() == typed
    qtbot.keyClick(line_edit, Qt.Key.Key_Return)
    assert combo.currentText() == typed
