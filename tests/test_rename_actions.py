"""Tests for RenameActions — preview, rename, renumber and undo."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

import pbrenamer.core.planner as _planmod
import pbrenamer.ui.rename_actions as _renmod
from pbrenamer.core import replacement as _repl
from pbrenamer.core.undo import UndoError
from pbrenamer.settings import set_extension_normalization
from pbrenamer.ui.main_window import MainWindow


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


class TestOnPreview:
    # ── Early-return guards ──────────────────────────────────────────────────

    def test_guard_no_current_dir(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = None
        window._ui.cmbPatternSearch.setCurrentText("a")
        window._renames.preview()  # returns before accessing tblFiles

    def test_guard_no_search(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.cmbPatternSearch.setCurrentText("")
        window._renames.preview()
        assert window._ui.tblFiles.topLevelItem(0).text(1) == ""

    def test_guard_invalid_regex(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radRegex.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("[invalid")
        window._ui.cmbPatternDest.setCurrentText("x")
        window._renames.preview()  # _validate_search_input returns False → return
        assert window._ui.tblFiles.topLevelItem(0).text(1) == ""

    def test_guard_invalid_replace(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        window._ui.radPattern.setChecked(True)
        window._ui.cmbPatternSearch.setCurrentText("{L}")
        window._ui.cmbPatternDest.setCurrentText("{bad{")
        window._renames.preview()  # _validate_replace_input returns False → return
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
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
        window._renames.preview()
        previews = {
            window._ui.tblFiles.topLevelItem(i).text(1)
            for i in range(window._ui.tblFiles.topLevelItemCount())
        }
        assert {"1.txt", "2.txt"} == previews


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
        window._renames.rename()  # all items have empty preview → early return

    def test_on_rename_same_name_noop(self, window, tmp_path):
        (tmp_path / "file.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        item = window._ui.tblFiles.topLevelItem(0)
        item.setText(1, "file.txt")  # same name → no rename needed
        window._renames.rename()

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
        window._renames.rename()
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
        window._renames.rename()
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
        window._renames.rename()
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
            window._renames.rename()
        mock_warn.assert_called_once()
        assert (tmp_path / "source.txt").exists()

    def test_on_undo(self, window, tmp_path, monkeypatch):
        window._files.current_dir = str(tmp_path)
        called = []
        monkeypatch.setattr(window._undo, "undo", lambda step=None: called.append(1))
        window._renames.undo()
        assert called

    def test_on_rename_conflict_lists_targets(self, window, tmp_path):
        (tmp_path / "source.txt").write_text("x")
        (tmp_path / "conflict.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        _find_item(window, str(tmp_path / "source.txt")).setText(1, "conflict.txt")
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._renames.rename()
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

        monkeypatch.setattr(_renmod.filetools.shutil, "move", _fail)
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._renames.rename()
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
        window._renames.rename()
        assert (tmp_path / "a.txt").read_text() == "B"

    def test_on_rename_into_sub_directory_and_undo(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.current_dir = str(tmp_path)
        window._files.reload()
        _find_item(window, str(tmp_path / "a.txt")).setText(1, "sub/a.txt")
        window._renames.rename()
        assert (tmp_path / "sub" / "a.txt").exists()
        window._renames.undo()
        assert sorted(os.listdir(tmp_path)) == ["a.txt"]

    def test_on_undo_error_shows_warning(self, window, tmp_path, monkeypatch):
        window._files.current_dir = str(tmp_path)

        def _fail(step=None):
            raise UndoError("gone")

        monkeypatch.setattr(window._undo, "undo", _fail)
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            window._renames.undo()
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
        assert window._renames._execute([(str(src), str(tmp_path / "g.txt"))], "t")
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
        assert window._renames._execute([(str(src), str(tmp_path / "g.txt"))], "t")
        assert not (tmp_path / "top").exists()
        assert window._files.current_dir == str(tmp_path)
