"""Tests for ProfileDialog — configuration of the current profile."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QDialog

from pbrenamer import profiles
from pbrenamer.ui.profile_dialog import ProfileDialog


@pytest.fixture
def dialog(qtbot):
    profiles.set_schema(field_count=3, field_titles=["Place", "Year"])
    ws = MagicMock()
    ws.load_geometry.return_value = None
    dlg = ProfileDialog(ws)
    qtbot.addWidget(dlg)
    return dlg


def _titles(dlg):
    return [e.text() for e in dlg._title_edits]


def test_loads_profile(dialog):
    ui = dialog._ui
    assert dialog.windowTitle() == "Profile configuration — default"
    assert ui.spnFieldCount.value() == 3
    assert _titles(dialog) == ["Place", "Year", "Field 3"]
    assert ui.edtVideoMarker.text() == ""
    assert not ui.chkRenameDirs.isChecked()
    assert ui.spnHistoryMax.value() == 20
    assert ui.cmbRenameModes.currentData() == "all"


def test_field_count_keeps_typed_titles(dialog):
    dialog._title_edits[0].setText("City")
    dialog._ui.spnFieldCount.setValue(2)
    assert _titles(dialog) == ["City", "Year"]
    dialog._ui.spnFieldCount.setValue(4)
    assert _titles(dialog) == ["City", "Year", "Field 3", "Field 4"]


def test_marker_rejects_forbidden_chars(dialog, qtbot):
    qtbot.keyClicks(dialog._ui.edtVideoMarker, "v_i{d}")
    assert dialog._ui.edtVideoMarker.text() == "vid"


def test_ok_saves(dialog):
    ui = dialog._ui
    ui.spnFieldCount.setValue(4)
    dialog._title_edits[1].setText("  ")
    ui.edtVideoMarker.setText(" vid ")
    ui.chkRenameDirs.setChecked(True)
    ui.spnHistoryMax.setValue(5)
    ui.cmbRenameModes.setCurrentIndex(ui.cmbRenameModes.findData("pattern"))
    ui.buttonBox.accepted.emit()
    assert dialog.result() == QDialog.DialogCode.Accepted
    data = profiles.load()
    assert data["schema"]["field_count"] == 4
    assert data["schema"]["field_titles"] == ["Place", "Field 2", "Field 3", "Field 4"]
    assert data["schema"]["video_marker"] == "vid"
    assert data["schema"]["rename_dirs"] is True
    assert data["display"]["history_max"] == 5
    assert data["rename_modes"] == "pattern"


def test_cancel_writes_nothing(dialog):
    dialog._ui.spnFieldCount.setValue(5)
    dialog._ui.buttonBox.rejected.emit()
    assert profiles.get_schema()["field_count"] == 3


class TestDisplayTab:
    def test_loads_defaults(self, dialog):
        ui = dialog._ui
        assert [ui.tabs.tabText(i) for i in range(ui.tabs.count())] == [
            "Schema",
            "Display",
            "Files",
            "Image viewer",
        ]
        assert not ui.chkThumbnails.isChecked()
        assert ui.spnThumbWidth.value() == 128
        assert ui.spnThumbHeight.value() == 128
        assert not ui.chkSidecarColumn.isChecked()
        assert not ui.chkSidecarFilter.isChecked()
        assert not ui.chkDateColumn.isChecked()
        assert ui.chkRememberSelection.isChecked()
        assert ui.edtSidecarExtension.text() == "xmp"
        assert not ui.chkDeleteEmptySidecars.isChecked()

    def test_extension_rejects_separators(self, dialog, qtbot):
        edit = dialog._ui.edtSidecarExtension
        edit.clear()
        qtbot.keyClicks(edit, "pp 3/x")
        assert edit.text() == "pp3x"

    def test_ok_saves(self, dialog):
        ui = dialog._ui
        ui.chkThumbnails.setChecked(True)
        ui.spnThumbWidth.setValue(96)
        ui.spnThumbHeight.setValue(64)
        ui.chkSidecarColumn.setChecked(True)
        ui.chkSidecarFilter.setChecked(True)
        ui.chkDateColumn.setChecked(True)
        ui.chkRememberSelection.setChecked(False)
        ui.edtSidecarExtension.setText(".prompt.txt")
        ui.chkDeleteEmptySidecars.setChecked(True)
        ui.buttonBox.accepted.emit()
        data = profiles.load()
        assert data["display"] == {
            "thumbnail_max_width": 96,
            "thumbnail_max_height": 64,
            "history_max": 20,
            "thumbnails": True,
            "sidecar_column": True,
            "sidecar_filter": True,
            "sort_by_date": False,
            "sort_reverse": False,
            "date_column": True,
            "remember_selection": False,
        }
        assert data["files"]["sidecar_new_extension"] == "prompt.txt"
        assert data["files"]["delete_empty_sidecars"] is True


class TestFilesAndViewerTabs:
    def test_loads_defaults(self, dialog):
        ui = dialog._ui
        assert ui.spnZoomStep.value() == 25
        assert ui.spnZoomMax.value() == 400
        assert ui.cmbMetadataSide.currentData() == "right"
        assert ui.chkExifAutoRotate.isChecked()
        assert ui.cmbDeletionMode.currentData() == "system"
        assert ui.chkConfirmDeletions.isChecked()
        assert ui.spnDeleteListMax.value() == 12
        assert not ui.chkPruneOnDelete.isChecked()
        assert not ui.chkPruneOnRename.isChecked()
        assert not ui.chkPruneParents.isChecked()
        assert not ui.chkPruneParents.isEnabled()

    def test_parents_option_enabled_by_either_option(self, dialog):
        ui = dialog._ui
        ui.chkPruneOnDelete.setChecked(True)
        assert ui.chkPruneParents.isEnabled()
        ui.chkPruneOnDelete.setChecked(False)
        ui.chkPruneOnRename.setChecked(True)
        assert ui.chkPruneParents.isEnabled()
        ui.chkPruneOnRename.setChecked(False)
        assert not ui.chkPruneParents.isEnabled()
        ui.chkPruneOnMove.setChecked(True)
        assert ui.chkPruneParents.isEnabled()

    def test_prune_options_saved(self, dialog):
        ui = dialog._ui
        ui.chkPruneOnDelete.setChecked(True)
        ui.chkPruneOnMove.setChecked(True)
        ui.chkPruneParents.setChecked(True)
        ui.buttonBox.accepted.emit()
        files = profiles.load()["files"]
        assert files["prune_dirs_on_delete"] is True
        assert files["prune_dirs_on_rename"] is False
        assert files["prune_dirs_on_move"] is True
        assert files["prune_parent_dirs"] is True

    def test_ok_saves(self, dialog):
        ui = dialog._ui
        ui.spnZoomStep.setValue(50)
        ui.spnZoomMax.setValue(800)
        ui.cmbMetadataSide.setCurrentIndex(ui.cmbMetadataSide.findData("left"))
        ui.chkExifAutoRotate.setChecked(False)
        ui.cmbDeletionMode.setCurrentIndex(ui.cmbDeletionMode.findData("session"))
        ui.chkConfirmDeletions.setChecked(False)
        ui.spnDeleteListMax.setValue(3)
        ui.buttonBox.accepted.emit()
        data = profiles.load()
        viewer, files = data["viewer"], data["files"]
        assert viewer["zoom_step_percent"] == 50
        assert viewer["zoom_max_percent"] == 800
        assert viewer["metadata_panel_side"] == "left"
        assert viewer["exif_auto_rotate"] is False
        assert files["deletion_mode"] == "session"
        assert files["confirm_deletions"] is False
        assert files["delete_list_max_files"] == 3

    def test_unknown_side_falls_back_to_right(self, qtbot):
        data = profiles.load()
        data["viewer"]["metadata_panel_side"] = "top"
        profiles.save(data)
        dlg = ProfileDialog(MagicMock(**{"load_geometry.return_value": None}))
        qtbot.addWidget(dlg)
        assert dlg._ui.cmbMetadataSide.currentData() == "right"
