"""Tests for MainWindow — enriched file list (thumbnails, sidecar options,
selection after renaming)."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QDialog, QMessageBox

import pbrenamer.ui.main_window as _mwmod
from pbrenamer import profiles
from pbrenamer.ui.main_window import MainWindow

_SCHEMA_TAB = 1


@pytest.fixture
def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    return w


def _selected(window):
    return sorted(i.text(0) for i in window._ui.tblFiles.selectedItems())


def _current(window):
    return window._ui.tblFiles.currentItem().text(0)


class TestDisplayCheckboxes:
    def test_dates_toggle_saves_profile(self, window, tmp_path):
        (tmp_path / "a.txt").write_text("x")
        window._files.set_directory(str(tmp_path))
        window._ui.chkDates.setChecked(True)
        assert profiles.load()["display"]["date_column"] is True
        assert not window._ui.tblFiles.isColumnHidden(4)
        assert window._files.all_items()[0].text(4) != ""
        window._ui.chkDates.setChecked(False)
        assert profiles.load()["display"]["date_column"] is False
        assert window._ui.tblFiles.isColumnHidden(4)

    def test_thumbnails_toggle_saves_profile(self, window, tmp_path):
        window._files.set_directory(str(tmp_path))
        window._ui.chkThumbnails.setChecked(True)
        assert profiles.load()["display"]["thumbnails"] is True
        assert not window._ui.tblFiles.isColumnHidden(2)
        window._ui.chkThumbnails.setChecked(False)
        assert profiles.load()["display"]["thumbnails"] is False
        assert window._ui.tblFiles.isColumnHidden(2)

    def test_profile_switch_applies_display(self, window):
        profiles.create("photos")
        profiles.use("photos", remember=False)
        data = profiles.load()
        data["display"].update(thumbnails=True, sidecar_column=True, date_column=True)
        profiles.save(data)
        profiles.use("default", remember=False)
        window._switch_profile("photos")
        assert window._ui.chkThumbnails.isChecked()
        assert window._ui.chkDates.isChecked()
        assert not window._ui.tblFiles.isColumnHidden(3)
        window._switch_profile("default")
        assert not window._ui.chkThumbnails.isChecked()
        assert not window._ui.chkDates.isChecked()
        assert window._ui.tblFiles.isColumnHidden(3)


class TestDialogsApplyDisplay:
    def test_profile_config(self, window, monkeypatch):
        def accept(dialog):
            data = profiles.load()
            data["display"]["sidecar_filter"] = True
            profiles.save(data)
            return QDialog.DialogCode.Accepted

        monkeypatch.setattr(_mwmod.ProfileDialog, "exec", accept)
        window._on_profile_config()
        assert window._ui.actSidecarFilter.isVisible()

    def test_sidecar_dialog(self, window, monkeypatch):
        called = []
        monkeypatch.setattr(_mwmod.SidecarDialog, "exec", lambda d: 0)
        monkeypatch.setattr(window._files, "apply_display", lambda: called.append(True))
        window._on_sidecar_files()
        assert called == [True]

    def test_history_reloads_filter(self, window, monkeypatch):
        monkeypatch.setattr(_mwmod.HistoryDialog, "exec", lambda d: 0)
        profiles.set_history("sidecar_filter", ["paris"])
        window._on_history()
        assert window._ui.cmbSidecarFilter.itemText(0) == "paris"


class TestSelectionAfterRename:
    def test_pattern_selects_renamed_files(self, window, tmp_path):
        for name in ("a.txt", "b.txt", "c.txt"):
            (tmp_path / name).write_text(name)
        window._files.set_directory(str(tmp_path))
        assert window._renames._execute(
            [(str(tmp_path / "a.txt"), str(tmp_path / "z.txt"))], "t"
        )
        assert _selected(window) == ["z.txt"]
        assert _current(window) == "z.txt"

    def test_schema_makes_next_row_current(self, window, tmp_path, monkeypatch):
        src = tmp_path / "src"
        src.mkdir()
        for name in ("a.jpg", "b.jpg", "c.jpg"):
            (src / name).write_text(name)
        window._ui.tabRules.setCurrentIndex(_SCHEMA_TAB)
        window._files.set_directory(str(src))
        window._files.select_paths([str(src / "a.jpg")])
        window._schema.edtDest.setText(str(tmp_path / "dest"))
        window._schema.set_fields(["Paris", "", "", "", "", ""])
        window._renames.preview()
        window._renames.rename()
        assert not (src / "a.jpg").exists()
        assert window._ui.tblFiles.selectedItems() == []
        assert _current(window) == "b.jpg"

    def test_focus_returns_to_list(self, window, tmp_path):
        """The Rename button had the focus: the list gets it back, so the
        restored selection is active."""
        (tmp_path / "a.txt").write_text("a")
        window._files.set_directory(str(tmp_path))
        window._ui.btnRename.setFocus()
        assert window._renames._execute(
            [(str(tmp_path / "a.txt"), str(tmp_path / "z.txt"))], "t"
        )
        assert window.focusWidget() is window._ui.tblFiles

    def test_auto_preview_follows_rename(self, window, tmp_path):
        """With auto-preview on, the preview is recomputed for the files
        left selected after the rename."""
        for name in ("a.txt", "b.txt"):
            (tmp_path / name).write_text(name)
        window._files.set_directory(str(tmp_path))
        window._ui.cmbPatternSearch.setCurrentText("{X}")
        window._ui.cmbPatternDest.setCurrentText("{1}_x")
        window._ui.chkAutoPreview.setChecked(True)
        window._files.select_paths([str(tmp_path / "a.txt")])
        window._renames.rename()
        item = window._ui.tblFiles.selectedItems()[0]
        assert item.text(0) == "a_x.txt"
        assert item.text(1) == "a_x_x.txt"
        window._ui.chkAutoPreview.setChecked(False)

    def test_failure_keeps_list(self, window, tmp_path, monkeypatch):
        (tmp_path / "a.txt").write_text("a")
        (tmp_path / "b.txt").write_text("b")
        window._files.set_directory(str(tmp_path))
        monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
        assert not window._renames._execute(
            [(str(tmp_path / "a.txt"), str(tmp_path / "b.txt"))], "t"
        )
        assert _current(window) == "a.txt"


class TestRememberedSelection:
    """Selection restored when coming back to a folder (#22)."""

    @pytest.fixture
    def dirs(self, window, tmp_path, qapp):
        # Run the start-up navigation now: it would replace the folder below.
        qapp.processEvents()
        window._ui.chkSidecarMode.setChecked(False)
        one, two = tmp_path / "one", tmp_path / "two"
        for folder in (one, two):
            folder.mkdir()
            for name in ("a.jpg", "a.xmp", "b.jpg", "b.xmp", "c.jpg"):
                (folder / name).write_text(name)
        window._files.set_directory(str(one))
        return one, two

    @staticmethod
    def _select(window, folder, *names):
        assert window._files.select_paths([str(folder / n) for n in names])

    @staticmethod
    def _round_trip(window, dirs):
        one, two = dirs
        window._files.set_directory(str(two))
        window._files.set_directory(str(one))

    @staticmethod
    def _is_default(window):
        return _selected(window) == [] and _current(window) == "a.jpg"

    def test_selection_and_current_row_restored(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg", "c.jpg")
        window._files.set_current_path(str(one / "c.jpg"))
        window._files.set_directory(str(two))
        assert self._is_default(window)
        self._select(window, two, "b.xmp")
        window._files.set_directory(str(one))
        assert _selected(window) == ["b.jpg", "c.jpg"]
        assert _current(window) == "c.jpg"
        assert window._files.file_count_text()[0] == "2/5"
        window._files.set_directory(str(two))
        assert _selected(window) == ["b.xmp"]

    def test_same_folder_written_otherwise(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg")
        window._files.set_directory(str(two))
        window._files.set_directory(f"{two}/../one")
        assert _selected(window) == ["b.jpg"]

    @pytest.mark.parametrize("names", [(), ("a.jpg",)])
    def test_default_state_forgets(self, window, dirs, names):
        one, _two = dirs
        self._select(window, one, "b.jpg")
        self._round_trip(window, dirs)
        window._ui.tblFiles.clearSelection()
        if names:
            self._select(window, one, *names)
        self._round_trip(window, dirs)
        assert self._is_default(window)
        assert len(window._files._memory) == 0

    def test_first_file_with_others_is_remembered(self, window, dirs):
        self._select(window, dirs[0], "a.jpg", "c.jpg")
        self._round_trip(window, dirs)
        assert _selected(window) == ["a.jpg", "c.jpg"]

    def test_first_sidecar_group_not_remembered(self, window, dirs):
        one, _two = dirs
        window._ui.chkSidecarMode.setChecked(True)
        self._select(window, one, "a.jpg")
        assert _selected(window) == ["a.jpg", "a.xmp"]
        self._round_trip(window, dirs)
        assert self._is_default(window)
        self._select(window, one, "b.jpg")
        self._round_trip(window, dirs)
        assert _selected(window) == ["b.jpg", "b.xmp"]

    def test_missing_files_ignored(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg", "c.jpg")
        window._files.set_directory(str(two))
        (one / "b.jpg").unlink()
        window._files.set_directory(str(one))
        assert _selected(window) == ["c.jpg"]
        assert _current(window) == "c.jpg"

    def test_no_file_left(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg")
        # Current row still listed, but not selected: the default applies.
        window._files.set_current_path(str(one / "c.jpg"))
        window._files.set_directory(str(two))
        (one / "b.jpg").unlink()
        window._files.set_directory(str(one))
        assert self._is_default(window)

    def test_filtered_out_files_ignored(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg", "b.xmp")
        window._files.set_directory(str(two))
        window._ui.edtFilter.setText("*.jpg")
        window._files.set_directory(str(one))
        assert _selected(window) == ["b.jpg"]

    def test_removed_folder_not_remembered(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg")
        one.rename(one.with_name("gone"))
        window._files.set_directory(str(two))
        assert len(window._files._memory) == 0

    def test_sidecar_checkbox_forgets(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg")
        window._files.set_directory(str(two))
        self._select(window, two, "c.jpg")
        window._ui.chkSidecarMode.setChecked(True)
        assert _selected(window) == ["c.jpg"]  # folder shown: kept
        window._files.set_directory(str(one))
        assert self._is_default(window)

    def test_rule_tab_with_other_sidecar_mode_forgets(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg")
        window._files.set_directory(str(two))
        assert window._schema.sidecar_mode()
        window._ui.tabRules.setCurrentIndex(_SCHEMA_TAB)
        assert len(window._files._memory) == 0

    @pytest.mark.parametrize("other_dir", [False, True])
    def test_profile_switch_forgets(self, window, dirs, other_dir):
        one, two = dirs
        self._select(window, one, "b.jpg")
        window._files.set_directory(str(two))
        self._select(window, two, "b.jpg")
        profiles.create("photos")
        if other_dir:
            profiles.use("photos", remember=False)
            data = profiles.load()
            data["last_dir"] = str(one)
            profiles.save(data)
            profiles.use("default", remember=False)
        window._switch_profile("photos")
        if other_dir:
            assert window._files.current_dir == str(one)
            assert _selected(window) == []
        assert len(window._files._memory) == 0

    def test_option_off(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg")
        window._files.set_directory(str(two))
        data = profiles.load()
        data["display"]["remember_selection"] = False
        profiles.save(data)
        window._files.apply_display()
        assert len(window._files._memory) == 0
        window._files.set_directory(str(one))
        assert self._is_default(window)
        self._select(window, one, "b.jpg")
        self._round_trip(window, dirs)
        assert self._is_default(window)

    def test_opened_file_takes_precedence(self, window, dirs):
        one, two = dirs
        self._select(window, one, "b.jpg", "c.jpg")
        window._files.set_directory(str(two))
        window._open_path_now(str(one), str(one / "b.xmp"))
        assert _selected(window) == ["b.xmp"]
