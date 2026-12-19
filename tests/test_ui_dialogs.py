"""Tests for UI dialogs — AboutDialog, SettingsDialog, HistoryDialog,
ShortcutsDialog, FileInfoWindow, PatternHelpDialog, WhitespaceLineEdit."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QMessageBox
from pytestqt.qtbot import QtBot

import pbrenamer.settings as _cfg

# ---------------------------------------------------------------------------
# AboutDialog
# ---------------------------------------------------------------------------


class TestAboutDialog:
    def test_dialog_opens(self, qtbot: QtBot):
        from pbrenamer.ui.about_dialog import AboutDialog

        dlg = AboutDialog()
        qtbot.addWidget(dlg)
        assert dlg is not None

    def test_version_label_not_empty(self, qtbot: QtBot):
        from pbrenamer.ui.about_dialog import AboutDialog

        dlg = AboutDialog()
        qtbot.addWidget(dlg)
        assert dlg._ui.lblVersion.text() != ""

    def test_python_version_label_matches_runtime(self, qtbot: QtBot):
        import platform

        from pbrenamer.ui.about_dialog import AboutDialog

        dlg = AboutDialog()
        qtbot.addWidget(dlg)
        assert dlg._ui.lblPythonVersion.text() == platform.python_version()

    def test_pyside_version_label_matches_runtime(self, qtbot: QtBot):
        from PySide6 import __version__ as pyside_version

        from pbrenamer.ui.about_dialog import AboutDialog

        dlg = AboutDialog()
        qtbot.addWidget(dlg)
        assert dlg._ui.lblPySideVersion.text() == pyside_version

    def test_optional_dependencies_rows(self, qtbot: QtBot):
        from pbrenamer.ui.about_dialog import AboutDialog, optional_dependencies

        dlg = AboutDialog()
        qtbot.addWidget(dlg)
        # License, Python, PySide6 and the section title come first.
        assert dlg._ui.formOptional.rowCount() == 4 + len(optional_dependencies())


class TestOptionalDependencies:
    def test_lists_all_packages(self):
        from pbrenamer.ui.about_dialog import optional_dependencies

        names = [name for name, _ in optional_dependencies()]
        assert names == ["Pillow", "pillow-heif", "pyexiv2", "mutagen", "pymediainfo"]

    def test_installed_package_shows_version(self):
        import PIL

        from pbrenamer.ui.about_dialog import optional_dependencies

        deps = dict(optional_dependencies())
        assert deps["Pillow"] == PIL.__version__

    def test_missing_package_is_none(self):
        import importlib

        from pbrenamer.ui import about_dialog

        real = importlib.import_module

        def fake_import(name, *args, **kwargs):
            if name == "mutagen":
                raise ImportError(name)
            return real(name, *args, **kwargs)

        with patch.object(about_dialog.importlib, "import_module", fake_import):
            deps = dict(about_dialog.optional_dependencies())
        assert deps["mutagen"] is None

    def test_native_library_version_appended(self):
        pillow_heif = pytest.importorskip("pillow_heif")

        from pbrenamer.ui.about_dialog import optional_dependencies

        deps = dict(optional_dependencies())
        assert f"libheif {pillow_heif.libheif_version()}" in deps["pillow-heif"]

    def test_missing_mediainfo_library_reported(self):
        pymediainfo = pytest.importorskip("pymediainfo")

        from pbrenamer.ui.about_dialog import optional_dependencies

        with patch.object(pymediainfo.MediaInfo, "can_parse", return_value=False):
            deps = dict(optional_dependencies())
        assert "MediaInfo library not found" in deps["pymediainfo"]

    def test_version_falls_back_to_metadata(self):
        from types import SimpleNamespace

        from pbrenamer.ui.about_dialog import _module_version

        with patch("pbrenamer.ui.about_dialog.version", return_value="1.2.3"):
            assert _module_version(SimpleNamespace(), "x") == "1.2.3"

    def test_unknown_version(self):
        from importlib.metadata import PackageNotFoundError
        from types import SimpleNamespace

        from pbrenamer.ui.about_dialog import _module_version

        with patch(
            "pbrenamer.ui.about_dialog.version", side_effect=PackageNotFoundError
        ):
            assert _module_version(SimpleNamespace(), "x") == "?"


class TestAuthorsHtml:
    def test_returns_string(self):
        from pbrenamer.ui.about_dialog import _authors_html

        result = _authors_html()
        assert isinstance(result, str)

    def test_contains_mailto_for_known_author(self):
        from pbrenamer.ui.about_dialog import _authors_html

        html = _authors_html()
        assert "mailto:" in html or html == ""

    def test_fallback_on_metadata_error(self):
        from pbrenamer.ui.about_dialog import _authors_html

        with patch("pbrenamer.ui.about_dialog.metadata", side_effect=Exception("fail")):
            result = _authors_html()
        assert result == ""

    def test_name_only_entry_no_link(self):
        from pbrenamer.ui.about_dialog import _authors_html

        with patch(
            "pbrenamer.ui.about_dialog.metadata",
            return_value=MagicMock(get_all=lambda k: ["Name Only <>"]),
        ):
            result = _authors_html()
        # Either empty addr or name without link — no crash
        assert isinstance(result, str)

    def test_dialog_sets_icon_pixmap_when_icon_is_set(self, qtbot: QtBot):
        from PySide6.QtGui import QIcon, QPixmap
        from PySide6.QtWidgets import QApplication

        from pbrenamer.ui.about_dialog import AboutDialog

        pm = QPixmap(64, 64)
        pm.fill()
        icon = QIcon(pm)
        original_icon = QApplication.windowIcon()
        QApplication.setWindowIcon(icon)
        try:
            dlg = AboutDialog()
            qtbot.addWidget(dlg)
            assert not dlg._ui.lblIcon.pixmap().isNull()
        finally:
            QApplication.setWindowIcon(original_icon)


# ---------------------------------------------------------------------------
# SettingsDialog
# ---------------------------------------------------------------------------


class TestSettingsDialog:
    @pytest.fixture
    def window_state(self):
        ws = MagicMock()
        ws.load_geometry.return_value = None
        return ws

    def test_dialog_opens(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg is not None

    def test_log_level_combo_contains_all_levels(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        items = [
            dlg._ui.cmbLogLevel.itemText(i) for i in range(dlg._ui.cmbLogLevel.count())
        ]
        for lvl in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
            assert lvl in items

    def test_language_combo_has_system_default(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.cmbLanguage.count() > 0
        assert dlg._ui.cmbLanguage.itemData(0) == ""

    def test_extension_case_saved_at_once(self, qtbot: QtBot, window_state):
        from pbrenamer import settings
        from pbrenamer.ui.settings_dialog import SettingsDialog

        settings.set_extension_normalization_case("lower")
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        combo = dlg._ui.cmbExtensionCase
        assert combo.currentData() == "lower"
        combo.setCurrentIndex(combo.findData("upper"))
        dlg.reject()
        assert settings.get_extension_normalization_case() == "upper"

    def test_accept_persists_settings(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        idx = dlg._ui.cmbLogLevel.findText("WARNING")
        dlg._ui.cmbLogLevel.setCurrentIndex(idx)
        dlg._ui.chkRestoreLastDir.setChecked(True)
        dlg._ui.spnPreviewDelay.setValue(300)
        dlg._save_and_accept()
        assert _cfg.get_log_level() == "WARNING"
        assert _cfg.get_restore_last_dir() is True
        assert _cfg.get_preview_delay() == 300

    def test_toolbar_icon_size_choices(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        _cfg.set_toolbar_icon_size(64)
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        combo = dlg._ui.cmbToolbarIconSize
        data = [combo.itemData(i) for i in range(combo.count())]
        assert data == [0, 16, 24, 32, 48, 64, 96, 128]
        assert combo.currentData() == 64
        combo.setCurrentIndex(0)
        dlg._save_and_accept()
        assert _cfg.get_toolbar_icon_size() == 0

    def test_button_icon_size_choices(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        _cfg.set_button_icon_size(32)
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        combo = dlg._ui.cmbButtonIconSize
        data = [combo.itemData(i) for i in range(combo.count())]
        assert data == [0, 16, 24, 32, 48, 64, 96, 128]
        assert combo.currentText() == "32 × 32"
        combo.setCurrentIndex(combo.findData(64))
        dlg._save_and_accept()
        assert _cfg.get_button_icon_size() == 64
        assert _cfg.get_toolbar_icon_size() == 0

    def _profile_items(self, dlg):
        combo = dlg._ui.cmbDefaultProfile
        return [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count())]

    def test_default_profile_choices(self, qtbot: QtBot, window_state):
        from pbrenamer import profiles
        from pbrenamer.ui.settings_dialog import SettingsDialog

        profiles.create("p")
        profiles.create(".hidden")
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        assert self._profile_items(dlg) == [
            ("Last profile used", ""),
            ("default", "default"),
            ("p", "p"),
        ]
        assert dlg._ui.cmbDefaultProfile.currentIndex() == 0

    def test_default_profile_saved(self, qtbot: QtBot, window_state):
        from pbrenamer import profiles
        from pbrenamer.ui.settings_dialog import SettingsDialog

        profiles.create("p")
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.cmbDefaultProfile.setCurrentIndex(
            dlg._ui.cmbDefaultProfile.findData("p")
        )
        dlg._save_and_accept()
        assert profiles.get_default() == "p"
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.cmbDefaultProfile.currentData() == "p"

    def test_missing_default_profile_kept(self, qtbot: QtBot, window_state):
        from pbrenamer import profiles
        from pbrenamer.ui.settings_dialog import SettingsDialog

        profiles.set_default("gone")
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        assert self._profile_items(dlg)[-1] == ("gone (not found)", "gone")
        assert dlg._ui.cmbDefaultProfile.currentData() == "gone"
        dlg._save_and_accept()
        assert profiles.get_default() == "gone"

    def test_saved_language_override_is_selected(self, qtbot: QtBot, window_state):
        import pbrenamer.i18n as i18n
        from pbrenamer.ui.settings_dialog import SettingsDialog

        i18n.set_language_override("fr")
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.cmbLanguage.currentData() == "fr"

    def test_reject_saves_geometry(self, qtbot: QtBot, tmp_path):
        from pbrenamer.ui.settings_dialog import SettingsDialog
        from pbrenamer.ui.window_state import WindowState

        ws = WindowState(tmp_path / "state.json")
        dlg = SettingsDialog(ws)
        qtbot.addWidget(dlg)
        dlg.show()
        qtbot.waitExposed(dlg)
        dlg.reject()
        assert ws.load_geometry("settings_dialog") is not None

    # ── Extension normalization tab ──────────────────────────────────────────

    def test_extension_tab_empty_shows_no_items(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.lstExtensionPairs.count() == 0

    def test_extension_tab_list_shows_saved_pairs(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        _cfg.set_extension_normalization([("jpeg", "jpg"), ("yml", "yaml")])
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.lstExtensionPairs.count() == 2

    def test_extension_tab_add_pair(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtExtensionFrom.setText("jpeg")
        dlg._ui.edtExtensionTo.setText("jpg")
        dlg._on_add_extension()
        assert _cfg.get_extension_normalization() == [("jpeg", "jpg")]
        assert dlg._ui.edtExtensionFrom.text() == ""
        assert dlg._ui.edtExtensionTo.text() == ""

    def test_extension_tab_add_pair_strips_leading_dot(
        self, qtbot: QtBot, window_state
    ):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtExtensionFrom.setText(".jpeg")
        dlg._ui.edtExtensionTo.setText(".jpg")
        dlg._on_add_extension()
        assert _cfg.get_extension_normalization() == [("jpeg", "jpg")]

    def test_extension_tab_add_pair_empty_from_is_noop(
        self, qtbot: QtBot, window_state
    ):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtExtensionFrom.setText("")
        dlg._ui.edtExtensionTo.setText("jpg")
        dlg._on_add_extension()
        assert _cfg.get_extension_normalization() == []

    def test_extension_tab_add_pair_empty_to_is_noop(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtExtensionFrom.setText("jpeg")
        dlg._ui.edtExtensionTo.setText("")
        dlg._on_add_extension()
        assert _cfg.get_extension_normalization() == []

    def test_extension_tab_remove_selected(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        _cfg.set_extension_normalization([("jpeg", "jpg"), ("yml", "yaml")])
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.lstExtensionPairs.setCurrentRow(0)
        dlg._on_remove_extension()
        assert _cfg.get_extension_normalization() == [("yml", "yaml")]

    def test_extension_tab_clear(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.settings_dialog import SettingsDialog

        _cfg.set_extension_normalization([("jpeg", "jpg")])
        dlg = SettingsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._on_clear_extension()
        assert _cfg.get_extension_normalization() == []


# ---------------------------------------------------------------------------
# SidecarDialog
# ---------------------------------------------------------------------------


class TestSidecarDialog:
    @pytest.fixture
    def window_state(self):
        ws = MagicMock()
        ws.load_geometry.return_value = None
        return ws

    def test_dialog_opens(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg is not None

    def test_has_one_tab_per_category_plus_common(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        # image, video, audio, other, common
        assert dlg._ui.tabs.count() == 5

    def test_reject_saves_geometry(self, qtbot: QtBot, tmp_path):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog
        from pbrenamer.ui.window_state import WindowState

        ws = WindowState(tmp_path / "state.json")
        dlg = SidecarDialog(ws)
        qtbot.addWidget(dlg)
        dlg.show()
        qtbot.waitExposed(dlg)
        dlg.reject()
        assert ws.load_geometry("sidecar_dialog") is not None

    # ── Base extensions ───────────────────────────────────────────────────────

    def test_base_ext_shows_defaults_not_empty(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.lstBaseExt["image"].count() > 0

    def test_base_ext_other_category_has_no_widgets(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        assert "other" not in dlg._ui.lstBaseExt

    def test_base_ext_add(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtBaseExt["image"].setText("qtestimg")
        dlg._on_add_base_ext("image")
        assert "qtestimg" in _cfg.get_sidecar_base_extensions("image")
        assert dlg._ui.edtBaseExt["image"].text() == ""

    def test_base_ext_add_strips_leading_dot(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtBaseExt["image"].setText(".qtestimg")
        dlg._on_add_base_ext("image")
        assert "qtestimg" in _cfg.get_sidecar_base_extensions("image")

    def test_base_ext_add_lowercases(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtBaseExt["image"].setText("QTESTIMG")
        dlg._on_add_base_ext("image")
        assert "qtestimg" in _cfg.get_sidecar_base_extensions("image")
        assert "QTESTIMG" not in _cfg.get_sidecar_base_extensions("image")

    def test_base_ext_add_duplicate_in_other_category_rejected(
        self, qtbot: QtBot, window_state
    ):
        from PySide6.QtWidgets import QMessageBox

        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        # "jpg" is already a default image extension.
        dlg._ui.edtBaseExt["video"].setText("jpg")
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            dlg._on_add_base_ext("video")
        mock_warn.assert_called_once()
        assert "jpg" not in _cfg.get_sidecar_base_extensions("video")
        assert "jpg" in _cfg.get_sidecar_base_extensions("image")
        assert dlg._ui.edtBaseExt["video"].text() == "jpg"

    def test_base_ext_add_duplicate_in_other_category_case_insensitive(
        self, qtbot: QtBot, window_state
    ):
        from PySide6.QtWidgets import QMessageBox

        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtBaseExt["video"].setText("JPG")
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            dlg._on_add_base_ext("video")
        mock_warn.assert_called_once()
        assert "jpg" not in _cfg.get_sidecar_base_extensions("video")

    def test_base_ext_add_same_category_reentry_allowed(
        self, qtbot: QtBot, window_state
    ):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtBaseExt["image"].setText("jpg")
        dlg._on_add_base_ext("image")
        assert _cfg.get_sidecar_base_extensions("image").count("jpg") == 2

    def test_base_ext_add_empty_is_noop(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        before = _cfg.get_sidecar_base_extensions("image")
        dlg._ui.edtBaseExt["image"].setText("")
        dlg._on_add_base_ext("image")
        assert _cfg.get_sidecar_base_extensions("image") == before

    def test_base_ext_remove_selected(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        _cfg.set_sidecar_base_extensions("image", ["jpg", "png"])
        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.lstBaseExt["image"].setCurrentRow(0)
        dlg._on_remove_base_ext("image")
        assert _cfg.get_sidecar_base_extensions("image") == ["png"]

    def test_base_ext_restore_defaults_only_this_category(
        self, qtbot: QtBot, window_state
    ):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        _cfg.set_sidecar_base_extensions("image", ["custom"])
        _cfg.set_sidecar_base_extensions("video", ["custom2"])
        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._on_restore_base_ext("image")
        assert _cfg.get_sidecar_base_extensions("image") != ["custom"]
        assert _cfg.get_sidecar_base_extensions("video") == ["custom2"]
        assert dlg._ui.lstBaseExt["image"].count() > 0

    # ── Sidecar suffixes ──────────────────────────────────────────────────────

    def test_suffix_shows_defaults_not_empty(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.lstSidecarSuffix["image"].count() > 0

    def test_suffix_other_category_has_widgets(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        assert "other" in dlg._ui.lstSidecarSuffix

    def test_suffix_add(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtSidecarSuffix["other"].setText("bak")
        dlg._on_add_sidecar_suffix("other")
        assert "bak" in _cfg.get_sidecar_suffixes("other")

    def test_suffix_add_duplicate_of_base_ext_rejected(
        self, qtbot: QtBot, window_state
    ):
        from PySide6.QtWidgets import QMessageBox

        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        # "jpg" is already a default image base extension.
        dlg._ui.edtSidecarSuffix["video"].setText("jpg")
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            dlg._on_add_sidecar_suffix("video")
        mock_warn.assert_called_once()
        assert "jpg" not in _cfg.get_sidecar_suffixes("video")
        assert dlg._ui.edtSidecarSuffix["video"].text() == "jpg"

    def test_suffix_add_duplicate_of_base_ext_case_insensitive(
        self, qtbot: QtBot, window_state
    ):
        from PySide6.QtWidgets import QMessageBox

        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtSidecarSuffix["video"].setText("JPG")
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            dlg._on_add_sidecar_suffix("video")
        mock_warn.assert_called_once()
        assert "JPG" not in _cfg.get_sidecar_suffixes("video")
        assert "jpg" not in _cfg.get_sidecar_suffixes("video")

    def test_suffix_add_empty_is_noop(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        before = _cfg.get_sidecar_suffixes("other")
        dlg._ui.edtSidecarSuffix["other"].setText("")
        dlg._on_add_sidecar_suffix("other")
        assert _cfg.get_sidecar_suffixes("other") == before

    def test_suffix_remove_selected(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        _cfg.set_sidecar_suffixes("other", ["a", "b"])
        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.lstSidecarSuffix["other"].setCurrentRow(0)
        dlg._on_remove_sidecar_suffix("other")
        assert _cfg.get_sidecar_suffixes("other") == ["b"]

    def test_suffix_restore_defaults_only_this_category(
        self, qtbot: QtBot, window_state
    ):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        _cfg.set_sidecar_suffixes("image", ["custom"])
        _cfg.set_sidecar_suffixes("video", ["custom2"])
        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._on_restore_sidecar_suffix("image")
        assert _cfg.get_sidecar_suffixes("image") != ["custom"]
        assert _cfg.get_sidecar_suffixes("video") == ["custom2"]

    def test_suffix_common_add(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtSidecarCommon.setText("meta")
        dlg._on_add_sidecar_common()
        assert _cfg.get_sidecar_common_suffixes() == ["meta"]
        assert dlg._ui.lstSidecarCommon.count() == 1

    def test_suffix_common_add_duplicate_of_base_ext_rejected(
        self, qtbot: QtBot, window_state
    ):
        from PySide6.QtWidgets import QMessageBox

        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        # "jpg" is already a default image base extension.
        dlg._ui.edtSidecarCommon.setText("jpg")
        with patch.object(QMessageBox, "warning", return_value=None) as mock_warn:
            dlg._on_add_sidecar_common()
        mock_warn.assert_called_once()
        assert _cfg.get_sidecar_common_suffixes() == []
        assert dlg._ui.edtSidecarCommon.text() == "jpg"

    def test_suffix_common_add_empty_is_noop(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtSidecarCommon.setText("")
        dlg._on_add_sidecar_common()
        assert _cfg.get_sidecar_common_suffixes() == []

    def test_suffix_common_remove_selected(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        _cfg.set_sidecar_common_suffixes(["meta", "extra"])
        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._ui.lstSidecarCommon.setCurrentRow(0)
        dlg._on_remove_sidecar_common()
        assert _cfg.get_sidecar_common_suffixes() == ["extra"]

    def test_suffix_common_restore_defaults(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.sidecar_dialog import SidecarDialog

        _cfg.set_sidecar_common_suffixes(["meta"])
        dlg = SidecarDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._on_restore_sidecar_common()
        assert _cfg.get_sidecar_common_suffixes() == []


# ---------------------------------------------------------------------------
# HistoryDialog
# ---------------------------------------------------------------------------


class TestHistoryDialog:
    @pytest.fixture
    def presets(self, tmp_path):
        from pbrenamer.ui.presets import PatternPresets

        return PatternPresets(tmp_path / "patterns")

    @pytest.fixture
    def window_state(self):
        ws = MagicMock()
        ws.load_geometry.return_value = None
        return ws

    def test_dialog_opens(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        assert dlg is not None

    def test_search_list_shows_defaults(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.lstSearch.count() > 0

    def test_replace_list_shows_defaults(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        assert dlg._ui.lstReplace.count() > 0

    def test_add_search_pattern_mode(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtSearch.setText("mypattern")
        dlg._ui.cmbSearchMode.setCurrentIndex(0)  # "pat" → "pattern"
        dlg._on_add_search()
        entries = presets.get_search()
        assert any(p == "mypattern" for _, p in entries)

    def test_add_search_regex_mode(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtSearch.setText(r"\d+")
        dlg._ui.cmbSearchMode.setCurrentIndex(1)  # "RE" → "regex"
        dlg._on_add_search()
        entries = presets.get_search()
        assert any(m == "regex" and p == r"\d+" for m, p in entries)

    def test_add_search_plain_mode(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtSearch.setText("plaintext")
        dlg._ui.cmbSearchMode.setCurrentIndex(2)  # "txt" → "plain"
        dlg._on_add_search()
        entries = presets.get_search()
        assert any(m == "plain" and p == "plaintext" for m, p in entries)

    def test_add_search_empty_is_noop(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        before = presets.get_search()
        dlg._ui.edtSearch.setText("")
        dlg._on_add_search()
        assert presets.get_search() == before

    def test_clear_search(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        presets.add_search("plain", "something")
        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        dlg._on_clear_search()
        from pbrenamer.ui.presets import _SEARCH_DEFAULTS

        assert presets.get_search() == list(_SEARCH_DEFAULTS)

    def test_remove_selected_search(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        presets.add_search("plain", "keep")
        presets.add_search("plain", "remove-me")
        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        dlg._ui.lstSearch.setCurrentRow(0)
        dlg._on_remove_search()
        entries = presets.get_search()
        assert all(p != "remove-me" for _, p in entries)

    def test_add_replace(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        dlg._ui.edtReplace.setText("{2}_{1}")
        dlg._on_add_replace()
        assert "{2}_{1}" in presets.get_replace()

    def test_add_replace_empty_is_noop(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        before = presets.get_replace()
        dlg._ui.edtReplace.setText("")
        dlg._on_add_replace()
        assert presets.get_replace() == before

    def test_clear_replace(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        presets.add_replace("{A}")
        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        dlg._on_clear_replace()
        from pbrenamer.ui.presets import _REPLACE_DEFAULTS

        assert presets.get_replace() == list(_REPLACE_DEFAULTS)

    def test_remove_selected_replace(self, qtbot: QtBot, presets, window_state):
        from pbrenamer.ui.history_dialog import HistoryDialog

        presets.add_replace("keep")
        presets.add_replace("remove-me")
        dlg = HistoryDialog(presets, window_state)
        qtbot.addWidget(dlg)
        dlg._ui.lstReplace.setCurrentRow(0)
        dlg._on_remove_replace()
        assert "remove-me" not in presets.get_replace()

    def test_reject_saves_geometry(self, qtbot: QtBot, presets, tmp_path):
        from pbrenamer.ui.history_dialog import HistoryDialog
        from pbrenamer.ui.window_state import WindowState

        ws = WindowState(tmp_path / "state.json")
        dlg = HistoryDialog(presets, ws)
        qtbot.addWidget(dlg)
        dlg.show()
        qtbot.waitExposed(dlg)
        dlg.reject()
        assert ws.load_geometry("history_dialog") is not None


# ---------------------------------------------------------------------------
# ShortcutsDialog
# ---------------------------------------------------------------------------


class TestShortcutsDialog:
    @pytest.fixture
    def window_state(self):
        ws = MagicMock()
        ws.load_geometry.return_value = None
        return ws

    def test_dialog_opens(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg is not None

    def test_empty_shortcuts_shows_no_items(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._list.count() == 0

    def test_list_shows_saved_shortcuts(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("Home", "/home/user"), ("Docs", "/home/user/docs")])
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        assert dlg._list.count() == 2

    def test_buttons_disabled_when_no_selection(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a")])
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.clearSelection()
        dlg._on_selection_changed()
        assert not dlg._btn_up.isEnabled()
        assert not dlg._btn_down.isEnabled()
        assert not dlg._btn_rename.isEnabled()
        assert not dlg._btn_remove.isEnabled()

    def test_move_up(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a"), ("B", "/b")])
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(1)
        dlg._on_move_up()
        shortcuts = _cfg.get_shortcuts()
        assert shortcuts[0] == ("B", "/b")
        assert shortcuts[1] == ("A", "/a")

    def test_move_up_noop_at_top(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a"), ("B", "/b")])
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(0)
        dlg._on_move_up()
        assert _cfg.get_shortcuts()[0] == ("A", "/a")

    def test_move_down(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a"), ("B", "/b")])
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(0)
        dlg._on_move_down()
        shortcuts = _cfg.get_shortcuts()
        assert shortcuts[0] == ("B", "/b")
        assert shortcuts[1] == ("A", "/a")

    def test_move_down_noop_at_bottom(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a"), ("B", "/b")])
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(1)
        dlg._on_move_down()
        assert _cfg.get_shortcuts()[1] == ("B", "/b")

    def _answer(self, monkeypatch, text, ok=True):
        asked = []

        def get_text(parent, title, label, text=""):
            asked.append(text)
            return answer, ok

        answer = text
        monkeypatch.setattr(
            "pbrenamer.ui.shortcuts_dialog.QInputDialog.getText", get_text
        )
        return asked

    def test_rename(self, qtbot: QtBot, window_state, monkeypatch):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a"), ("B", "/b")])
        asked = self._answer(monkeypatch, "  New B  ")
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(1)
        dlg._on_rename()
        assert asked == ["B"]
        assert _cfg.get_shortcuts() == [("A", "/a"), ("New B", "/b")]
        assert dlg._list.currentRow() == 1
        assert dlg._list.item(1).text().startswith("New B")

    def test_rename_by_double_click(self, qtbot: QtBot, window_state, monkeypatch):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a")])
        self._answer(monkeypatch, "Z")
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(0)
        dlg._list.itemDoubleClicked.emit(dlg._list.item(0))
        assert _cfg.get_shortcuts() == [("Z", "/a")]

    @pytest.mark.parametrize(("text", "ok"), [("X", False), ("   ", True)])
    def test_rename_cancelled_or_empty(
        self, qtbot: QtBot, window_state, monkeypatch, text, ok
    ):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a")])
        self._answer(monkeypatch, text, ok)
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(0)
        dlg._on_rename()
        assert _cfg.get_shortcuts() == [("A", "/a")]

    def test_rename_noop_without_selection(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._on_rename()  # must not raise

    def test_remove_item(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a"), ("B", "/b")])
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(0)
        dlg._on_remove()
        shortcuts = _cfg.get_shortcuts()
        assert ("A", "/a") not in shortcuts

    def test_remove_noop_when_no_item(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._on_remove()  # must not raise

    def test_selection_changed_updates_buttons(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog

        _cfg.set_shortcuts([("A", "/a"), ("B", "/b")])
        dlg = ShortcutsDialog(window_state)
        qtbot.addWidget(dlg)
        dlg._list.setCurrentRow(1)
        dlg._on_selection_changed()
        assert dlg._btn_up.isEnabled()
        assert not dlg._btn_down.isEnabled()
        assert dlg._btn_remove.isEnabled()

    def test_reject_saves_geometry(self, qtbot: QtBot, tmp_path):
        from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog
        from pbrenamer.ui.window_state import WindowState

        ws = WindowState(tmp_path / "state.json")
        dlg = ShortcutsDialog(ws)
        qtbot.addWidget(dlg)
        dlg.show()
        qtbot.waitExposed(dlg)
        dlg.reject()
        assert ws.load_geometry("shortcuts_dialog") is not None


# ---------------------------------------------------------------------------
# FileInfoWindow
# ---------------------------------------------------------------------------


class TestDetectType:
    def test_directory(self, tmp_path):
        from pbrenamer.ui.metadata_view import detect_type as _detect_type

        assert _detect_type(str(tmp_path)) == "directory"

    def test_other_for_unknown_extension(self, tmp_path):
        from pbrenamer.ui.metadata_view import detect_type as _detect_type

        p = tmp_path / "file.xyz"
        p.touch()
        assert _detect_type(str(p)) == "other"

    def test_image_for_jpeg(self, tmp_path):
        from pbrenamer.core import image_meta
        from pbrenamer.ui.metadata_view import detect_type as _detect_type

        p = tmp_path / "photo.jpg"
        p.touch()
        with patch.object(image_meta, "can_read", return_value=True):
            assert _detect_type(str(p)) == "image"

    def test_audio_for_mp3(self, tmp_path):
        from pbrenamer.core import audio_meta, image_meta
        from pbrenamer.ui.metadata_view import detect_type as _detect_type

        p = tmp_path / "song.mp3"
        p.touch()
        with (
            patch.object(image_meta, "can_read", return_value=False),
            patch.object(audio_meta, "can_read", return_value=True),
        ):
            assert _detect_type(str(p)) == "audio"

    def test_video_for_mp4(self, tmp_path):
        from pbrenamer.core import audio_meta, image_meta, video_meta
        from pbrenamer.ui.metadata_view import detect_type as _detect_type

        p = tmp_path / "clip.mp4"
        p.touch()
        with (
            patch.object(image_meta, "can_read", return_value=False),
            patch.object(video_meta, "can_read", return_value=True),
            patch.object(audio_meta, "can_read", return_value=False),
        ):
            assert _detect_type(str(p)) == "video"

    def test_mp4_not_classified_as_audio_when_video_track_present(self, tmp_path):
        # Regression: audio_meta.can_read used to return True for MP4 containers
        # because mutagen can read their tags; now it returns False when pymediainfo
        # finds a video track. Even if audio_meta.can_read were True, video is
        # checked first in _detect_type and must win.
        from pbrenamer.core import audio_meta, image_meta, video_meta
        from pbrenamer.ui.metadata_view import detect_type as _detect_type

        p = tmp_path / "movie.mp4"
        p.touch()
        with (
            patch.object(image_meta, "can_read", return_value=False),
            patch.object(video_meta, "can_read", return_value=True),
            patch.object(audio_meta, "can_read", return_value=True),
        ):
            assert _detect_type(str(p)) == "video"


class TestFmt:
    def test_datetime(self):
        import datetime

        from pbrenamer.ui.metadata_view import fmt as _fmt

        dt = datetime.datetime(2024, 3, 15, 10, 30, 0)
        assert _fmt(dt) == "2024-03-15_103000"

    def test_date(self):
        import datetime

        from pbrenamer.ui.metadata_view import fmt as _fmt

        d = datetime.date(2024, 3, 15)
        assert _fmt(d) == "2024-03-15"

    def test_string(self):
        from pbrenamer.ui.metadata_view import fmt as _fmt

        assert _fmt("hello") == "hello"

    def test_integer(self):
        from pbrenamer.ui.metadata_view import fmt as _fmt

        assert _fmt(42) == "42"


class TestFileInfoWindow:
    @pytest.fixture
    def window_state(self):
        ws = MagicMock()
        ws.load_geometry.return_value = None
        return ws

    def test_window_opens(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        assert w is not None

    def test_show_empty(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.show_empty()
        assert not w._lbl_status.isHidden()
        assert w._tree.isHidden()

    def test_show_multiple(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.show_multiple()
        assert not w._lbl_status.isHidden()
        assert w._tree.isHidden()

    def test_update_file_for_regular_file(self, qtbot: QtBot, tmp_path, window_state):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        p = tmp_path / "test.txt"
        p.write_text("hello", encoding="utf-8")
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.update_file(str(p))
        assert not w._tree.isHidden()
        assert not w._lbl_info.isHidden()

    def test_update_file_for_directory(self, qtbot: QtBot, tmp_path, window_state):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.update_file(str(tmp_path))
        assert not w._tree.isHidden()

    def test_update_file_with_image(self, qtbot: QtBot, tmp_path, window_state):
        from pbrenamer.core import image_meta
        from pbrenamer.ui.file_info_window import FileInfoWindow

        p = tmp_path / "photo.jpg"
        p.touch()
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        with patch.object(image_meta, "can_read", return_value=True):
            w.update_file(str(p))
        assert not w._tree.isHidden()

    def test_update_file_with_audio(self, qtbot: QtBot, tmp_path, window_state):
        from pbrenamer.core import audio_meta, image_meta
        from pbrenamer.ui.file_info_window import FileInfoWindow

        p = tmp_path / "song.mp3"
        p.touch()
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        with (
            patch.object(image_meta, "can_read", return_value=False),
            patch.object(audio_meta, "can_read", return_value=True),
        ):
            w.update_file(str(p))
        assert not w._tree.isHidden()

    def test_update_file_with_video(self, qtbot: QtBot, tmp_path, window_state):
        from pbrenamer.core import audio_meta, image_meta, video_meta
        from pbrenamer.ui.file_info_window import FileInfoWindow

        p = tmp_path / "clip.mp4"
        p.touch()
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        with (
            patch.object(image_meta, "can_read", return_value=False),
            patch.object(video_meta, "can_read", return_value=True),
            patch.object(audio_meta, "can_read", return_value=False),
        ):
            w.update_file(str(p))
        assert not w._tree.isHidden()

    def test_update_file_title_contains_filename(
        self, qtbot: QtBot, tmp_path, window_state
    ):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        p = tmp_path / "myfile.txt"
        p.touch()
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.update_file(str(p))
        assert "myfile.txt" in w.windowTitle()

    def test_universal_fields_oserror(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.update_file("/this/path/does/not/exist/at/all.txt")
        assert w._tree.topLevelItemCount() > 0

    def test_double_click_leaf_emits_field_requested(
        self, qtbot: QtBot, tmp_path, window_state
    ):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        p = tmp_path / "test.txt"
        p.write_text("x")
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.update_file(str(p))

        received = []
        w.field_requested.connect(received.append)
        section = w._tree.topLevelItem(0)
        leaf = section.child(0)
        w._tree._on_item_double_clicked(leaf, 0)
        assert received == [leaf.text(0)]

    def test_double_click_section_header_is_noop(
        self, qtbot: QtBot, tmp_path, window_state
    ):
        from pbrenamer.ui.file_info_window import FileInfoWindow

        p = tmp_path / "test.txt"
        p.write_text("x")
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.update_file(str(p))

        received = []
        w.field_requested.connect(received.append)
        section = w._tree.topLevelItem(0)
        w._tree._on_item_double_clicked(section, 0)
        assert received == []

    def test_context_menu_on_leaf_emits_field_requested(
        self, qtbot: QtBot, tmp_path, window_state, monkeypatch
    ):
        import pbrenamer.ui.metadata_view as fiw
        from pbrenamer.ui.file_info_window import FileInfoWindow

        mock_menu = MagicMock()
        mock_action = MagicMock()
        mock_menu.addAction.return_value = mock_action
        mock_menu.exec.return_value = mock_action
        monkeypatch.setattr(fiw, "QMenu", lambda parent: mock_menu)

        p = tmp_path / "test.txt"
        p.write_text("x")
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.show()
        qtbot.waitExposed(w)
        w.update_file(str(p))

        received = []
        w.field_requested.connect(received.append)
        section = w._tree.topLevelItem(0)
        leaf = section.child(0)
        rect = w._tree.visualItemRect(leaf)
        w._tree._on_context_menu(rect.center())
        assert len(received) == 1
        assert received[0] == leaf.text(0)

    def test_context_menu_on_section_header_is_noop(
        self, qtbot: QtBot, tmp_path, window_state, monkeypatch
    ):
        import pbrenamer.ui.metadata_view as fiw
        from pbrenamer.ui.file_info_window import FileInfoWindow

        mock_menu = MagicMock()
        monkeypatch.setattr(fiw, "QMenu", lambda parent: mock_menu)

        p = tmp_path / "test.txt"
        p.write_text("x")
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.show()
        qtbot.waitExposed(w)
        w.update_file(str(p))

        received = []
        w.field_requested.connect(received.append)
        section = w._tree.topLevelItem(0)
        rect = w._tree.visualItemRect(section)
        w._tree._on_context_menu(rect.center())
        assert received == []
        mock_menu.exec.assert_not_called()

    def test_context_menu_action_not_chosen_no_signal(
        self, qtbot: QtBot, tmp_path, window_state, monkeypatch
    ):
        import pbrenamer.ui.metadata_view as fiw
        from pbrenamer.ui.file_info_window import FileInfoWindow

        mock_menu = MagicMock()
        mock_action = MagicMock()
        mock_menu.addAction.return_value = mock_action
        mock_menu.exec.return_value = None  # user dismissed menu
        monkeypatch.setattr(fiw, "QMenu", lambda parent: mock_menu)

        p = tmp_path / "test.txt"
        p.write_text("x")
        w = FileInfoWindow(window_state)
        qtbot.addWidget(w)
        w.show()
        qtbot.waitExposed(w)
        w.update_file(str(p))

        received = []
        w.field_requested.connect(received.append)
        section = w._tree.topLevelItem(0)
        leaf = section.child(0)
        rect = w._tree.visualItemRect(leaf)
        w._tree._on_context_menu(rect.center())
        assert received == []

    def test_close_event_saves_geometry(self, qtbot: QtBot, tmp_path):
        from pbrenamer.ui.file_info_window import FileInfoWindow
        from pbrenamer.ui.window_state import WindowState

        ws = WindowState(tmp_path / "state.json")
        w = FileInfoWindow(ws)
        qtbot.addWidget(w)
        w.show()
        qtbot.waitExposed(w)
        w.close()
        assert ws.load_geometry("file_info") is not None


# ---------------------------------------------------------------------------
# PatternHelpDialog
# ---------------------------------------------------------------------------


class TestPatternHelpDialog:
    @pytest.fixture
    def window_state(self, tmp_path):
        from pbrenamer.ui.window_state import WindowState

        return WindowState(tmp_path / "state.json")

    def test_dialog_opens(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.pattern_help import PatternHelpDialog

        dlg = PatternHelpDialog(
            html="<b>Help</b>",
            title="Test Help",
            state_key="test_help",
            window_state=window_state,
        )
        qtbot.addWidget(dlg)
        assert dlg.windowTitle() == "Test Help"

    def test_dialog_uses_default_size_when_no_saved_geo(
        self, qtbot: QtBot, window_state
    ):
        from pbrenamer.ui.pattern_help import PatternHelpDialog

        dlg = PatternHelpDialog(
            html="<b>Help</b>",
            title="Test Help",
            state_key="test_help",
            window_state=window_state,
        )
        qtbot.addWidget(dlg)
        assert dlg.width() == 560
        assert dlg.height() == 500

    def test_dialog_restores_saved_geometry(self, qtbot: QtBot, window_state):

        from pbrenamer.ui.pattern_help import PatternHelpDialog

        dlg1 = PatternHelpDialog(
            html="",
            title="T",
            state_key="key1",
            window_state=window_state,
        )
        qtbot.addWidget(dlg1)
        dlg1.resize(700, 600)
        dlg1.show()
        qtbot.waitExposed(dlg1)
        window_state.save_geometry(
            "key1", dlg1.x(), dlg1.y(), dlg1.width(), dlg1.height()
        )

        dlg2 = PatternHelpDialog(
            html="",
            title="T",
            state_key="key1",
            window_state=window_state,
        )
        qtbot.addWidget(dlg2)
        dlg2.show()
        qtbot.waitExposed(dlg2)
        assert dlg2.geometry() == dlg1.geometry()

    def test_close_event_saves_geometry(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.pattern_help import PatternHelpDialog

        dlg = PatternHelpDialog(
            html="",
            title="T",
            state_key="close_test",
            window_state=window_state,
        )
        qtbot.addWidget(dlg)
        dlg.show()
        dlg.close()
        result = window_state.load_geometry("close_test")
        assert result is not None
        x, y, w, h = result
        assert w > 0 and h > 0

    def test_search_help_opens(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.pattern_help import PatternHelpDialog, search_html

        dlg = PatternHelpDialog(
            html=search_html(),
            title="Search Help",
            state_key="search_help",
            window_state=window_state,
        )
        qtbot.addWidget(dlg)
        assert dlg is not None

    def test_replace_help_opens(self, qtbot: QtBot, window_state):
        from pbrenamer.ui.pattern_help import PatternHelpDialog, replace_html

        dlg = PatternHelpDialog(
            html=replace_html(),
            title="Replace Help",
            state_key="replace_help",
            window_state=window_state,
        )
        qtbot.addWidget(dlg)
        assert dlg is not None


# ---------------------------------------------------------------------------
# WhitespaceLineEdit
# ---------------------------------------------------------------------------


class TestWhitespaceLineEdit:
    def test_instantiation(self, qtbot: QtBot):
        from pbrenamer.ui.widgets import WhitespaceLineEdit

        w = WhitespaceLineEdit()
        qtbot.addWidget(w)
        assert w is not None

    def test_uses_fixed_font(self, qtbot: QtBot):
        from PySide6.QtGui import QFontDatabase

        from pbrenamer.ui.widgets import WhitespaceLineEdit

        w = WhitespaceLineEdit()
        qtbot.addWidget(w)
        fixed = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        assert w.font().family() == fixed.family()

    def _force_paint(self, w):
        """Force a synchronous paint cycle via QWidget.render()."""
        from PySide6.QtGui import QPixmap

        pm = QPixmap(max(w.width(), 1), max(w.height(), 1))
        w.render(pm)

    def test_paint_event_no_crash_with_empty_text(self, qtbot: QtBot):
        from pbrenamer.ui.widgets import WhitespaceLineEdit

        w = WhitespaceLineEdit()
        qtbot.addWidget(w)
        w.resize(300, 30)
        w.setText("")
        self._force_paint(w)

    def test_paint_event_no_crash_with_spaces(self, qtbot: QtBot):
        from pbrenamer.ui.widgets import WhitespaceLineEdit

        w = WhitespaceLineEdit()
        qtbot.addWidget(w)
        w.resize(300, 30)
        w.setText("hello world foo")
        self._force_paint(w)

    def test_paint_event_no_crash_with_tabs(self, qtbot: QtBot):
        from pbrenamer.ui.widgets import WhitespaceLineEdit

        w = WhitespaceLineEdit()
        qtbot.addWidget(w)
        w.resize(300, 30)
        w.setText("a\tb\tc")
        self._force_paint(w)

    def test_paint_event_no_crash_with_no_whitespace(self, qtbot: QtBot):
        from pbrenamer.ui.widgets import WhitespaceLineEdit

        w = WhitespaceLineEdit()
        qtbot.addWidget(w)
        w.resize(300, 30)
        w.setText("NoSpaces")
        self._force_paint(w)

    def test_paint_event_mixed_whitespace(self, qtbot: QtBot):
        from pbrenamer.ui.widgets import WhitespaceLineEdit

        w = WhitespaceLineEdit()
        qtbot.addWidget(w)
        w.resize(400, 30)
        w.setText("a b\tc d")
        self._force_paint(w)

    def test_paint_event_clipped_whitespace(self, qtbot: QtBot):
        """Whitespace characters that scroll out of view should be clipped (line 66)."""
        from pbrenamer.ui.widgets import WhitespaceLineEdit

        w = WhitespaceLineEdit()
        qtbot.addWidget(w)
        w.resize(30, 30)  # very narrow widget
        long_text = "A" * 50 + " " + "B" * 50  # space is far right, outside clip rect
        w.setText(long_text)
        w.setCursorPosition(len(long_text))  # scroll to end
        self._force_paint(w)


# ---------------------------------------------------------------------------
# HistoryDialog — schema field histories
# ---------------------------------------------------------------------------


class TestSortFold:
    def test_case_and_diacritics(self):
        from pbrenamer.ui.history_dialog import sort_fold

        folds = {sort_fold(t) for t in ("O", "o", "Ô", "ô", "Ǫ")}
        assert folds == {"o"}

    def test_ligatures(self):
        from pbrenamer.ui.history_dialog import sort_fold

        assert sort_fold("Œuf") == sort_fold("œuf") == sort_fold("OEuf") == "oeuf"
        assert sort_fold("Æther") == "aether"

    @pytest.mark.parametrize(
        ("items", "reverse", "expected"),
        [
            (["cerise", "Abricot", "banane"], False, ["Abricot", "banane", "cerise"]),
            (["cerise", "Abricot", "banane"], True, ["cerise", "banane", "Abricot"]),
            (["cerise", "banane", "ANANAS"], False, ["ANANAS", "banane", "cerise"]),
            (["Ôtage", "Œuvre", "Abricot"], False, ["Abricot", "Œuvre", "Ôtage"]),
            (["", "banane", "Abricot"], False, ["Abricot", "banane", ""]),
            (["", "Abricot", "banane"], True, ["banane", "Abricot", ""]),
        ],
    )
    def test_sorted_history(self, items, reverse, expected):
        from pbrenamer.ui.history_dialog import sorted_history

        assert sorted_history(items, reverse=reverse) == expected


class TestFieldHistoryWidget:
    @pytest.fixture
    def make(self, qtbot: QtBot):
        from pbrenamer import profiles
        from pbrenamer.ui.history_dialog import FieldHistoryWidget

        def make(items, row=-1):
            profiles.set_history("field_0", items)
            w = FieldHistoryWidget("field_0")
            qtbot.addWidget(w)
            w.list.setCurrentRow(row)
            return w

        return make

    @staticmethod
    def _saved():
        from pbrenamer import profiles

        return profiles.get_history("field_0")

    def test_loads_history(self, make):
        w = make(["A", "B", "C"])
        assert w.items() == ["A", "B", "C"]
        assert w.key == "field_0"

    def test_move_up(self, make):
        w = make(["A", "B", "C"], row=1)
        w.btnUp.click()
        assert self._saved() == ["B", "A", "C"]
        assert w.list.currentRow() == 0
        assert not w.btnUp.isEnabled()
        w._move_up()
        assert self._saved() == ["B", "A", "C"]

    def test_move_down(self, make):
        w = make(["A", "B", "C"], row=1)
        w.btnDown.click()
        assert self._saved() == ["A", "C", "B"]
        assert not w.btnDown.isEnabled()
        w._move_down()
        assert self._saved() == ["A", "C", "B"]

    def test_move_down_no_selection(self, make):
        w = make(["A", "B"])
        w._move_down()
        assert w.items() == ["A", "B"]

    def test_sort(self, make):
        w = make(["cerise", "Abricot", "banane"])
        w.btnSortAsc.click()
        assert self._saved() == ["Abricot", "banane", "cerise"]
        w.btnSortDesc.click()
        assert self._saved() == ["cerise", "banane", "Abricot"]

    def test_delete(self, make):
        w = make(["A", "B", "C"], row=2)
        w.btnDelete.click()
        assert self._saved() == ["A", "B"]
        assert w.list.currentRow() == 1

    def test_delete_no_selection(self, make):
        w = make(["A"])
        w._delete_selected()
        assert w.items() == ["A"]

    @pytest.mark.parametrize(
        ("answer", "expected"),
        [
            (QMessageBox.StandardButton.Yes, []),
            (QMessageBox.StandardButton.No, ["A", "B"]),
        ],
    )
    def test_clear_all(self, make, monkeypatch, answer, expected):
        monkeypatch.setattr(QMessageBox, "question", lambda *a: answer)
        w = make(["A", "B"])
        w.btnClear.click()
        assert w.items() == expected

    def test_clear_all_empty(self, make, monkeypatch):
        monkeypatch.setattr(QMessageBox, "question", lambda *a: pytest.fail("asked"))
        w = make([])
        w._clear_all()

    def test_buttons(self, make):
        w = make(["A", "B", "C"], row=1)
        assert w.btnUp.isEnabled() and w.btnDown.isEnabled()
        w = make(["A"])
        assert not w.btnDelete.isEnabled()
        assert not w.btnSortAsc.isEnabled() and not w.btnSortDesc.isEnabled()
        assert w.btnClear.isEnabled()

    def test_drag_reorder_saved(self, make):
        w = make(["A", "B", "C"])
        w.list.model().moveRow(w.list.rootIndex(), 0, w.list.rootIndex(), 3)
        assert self._saved() == ["B", "C", "A"]


class TestHistoryDialogFields:
    def test_one_tab_per_field(self, qtbot: QtBot):
        from pbrenamer import profiles
        from pbrenamer.ui.history_dialog import HistoryDialog
        from pbrenamer.ui.presets import PatternPresets

        profiles.set_schema(field_count=3, field_titles=["Place", "Year"])
        ws = MagicMock()
        ws.load_geometry.return_value = None
        dlg = HistoryDialog(PatternPresets(), ws)
        qtbot.addWidget(dlg)
        tabs = dlg._ui.tabs
        assert [tabs.tabText(i) for i in range(tabs.count())] == [
            "Patterns",
            "Place",
            "Year",
            "Field 3",
            "Sidecar filter",
        ]
        assert [w.key for w in dlg.field_widgets] == ["field_0", "field_1", "field_2"]
        assert dlg.filter_widget.key == "sidecar_filter"
