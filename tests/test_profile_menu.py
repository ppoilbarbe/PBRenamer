"""Tests for ProfileMenu — choose, create, duplicate, rename, delete."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QInputDialog, QMessageBox

from pbrenamer import profiles
from pbrenamer.ui.main_window import MainWindow
from pbrenamer.ui.presets import PatternPresets


@pytest.fixture
def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    return w


def _answer(monkeypatch, button):
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: button)


def _text(monkeypatch, name, ok=True):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: (name, ok))


class TestProfileMenu:
    def test_title(self, window):
        assert window.windowTitle() == "PBRenamer"

    def test_new_profile(self, window, monkeypatch):
        _text(monkeypatch, " photos ")
        window._ui.actionProfileNew.trigger()
        assert profiles.current() == "photos"
        assert window.windowTitle() == "PBRenamer [photos]"
        assert "photos" in window.statusBar().currentMessage()

    @pytest.mark.parametrize(("name", "ok"), [("", True), ("x", False)])
    def test_new_cancelled(self, window, monkeypatch, name, ok):
        _text(monkeypatch, name, ok)
        window._ui.actionProfileNew.trigger()
        assert profiles.list_profiles() == ["default"]

    @pytest.mark.parametrize("name", ["a b", ".hidden", "a.b", "default"])
    def test_new_invalid_or_existing(self, window, monkeypatch, name):
        _text(monkeypatch, name)
        warnings = []
        monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a))
        window._ui.actionProfileNew.trigger()
        assert warnings
        assert profiles.current() == "default"
        assert profiles.list_profiles(include_hidden=True) == ["default"]

    def test_duplicate(self, window, monkeypatch, tmp_path):
        window._schema.edtDest.setText(str(tmp_path))
        _text(monkeypatch, "copy")
        window._ui.actionProfileDuplicate.trigger()
        assert profiles.current() == "copy"
        assert profiles.get_schema()["dest"] == str(tmp_path)

    @pytest.mark.parametrize("name", ["copy", ".copy"])
    def test_duplicate_existing_or_invalid(self, window, monkeypatch, name):
        profiles.create("copy")
        _text(monkeypatch, name)
        warnings = []
        monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a))
        window._ui.actionProfileDuplicate.trigger()
        assert warnings
        assert profiles.current() == "default"
        assert profiles.list_profiles(include_hidden=True) == ["copy", "default"]

    def test_duplicate_cancelled(self, window, monkeypatch):
        _text(monkeypatch, "copy", ok=False)
        window._ui.actionProfileDuplicate.trigger()
        assert not profiles.exists("copy")

    def test_delete_nothing(self, window, monkeypatch):
        profiles.create(".hidden")
        infos = []
        monkeypatch.setattr(QMessageBox, "information", lambda *a: infos.append(a))
        window._ui.actionProfileDelete.trigger()
        assert infos
        assert profiles.list_profiles(include_hidden=True) == [".hidden", "default"]

    def test_delete_current_default_falls_back(self, window, monkeypatch):
        profiles.create("b")
        profiles.create("a")
        self._delete(window, monkeypatch, "default", QMessageBox.StandardButton.Yes)
        assert profiles.list_profiles() == ["a", "b"]
        assert profiles.current() == "a"
        assert window.windowTitle() == "PBRenamer [a]"

    def _delete(self, window, monkeypatch, name, answer, ok=True):
        seen = {}

        def get_item(_parent, _title, _label, names, index, _editable):
            seen.update(names=names, index=index)
            return name, ok

        monkeypatch.setattr(QInputDialog, "getItem", get_item)
        _answer(monkeypatch, answer)
        window._ui.actionProfileDelete.trigger()
        return seen

    def test_delete_current(self, window, monkeypatch):
        profiles.create(".hidden")
        profiles.create("a")
        profiles.create("p")
        window._switch_profile("p")
        seen = self._delete(window, monkeypatch, "p", QMessageBox.StandardButton.Yes)
        assert seen == {"names": ["a", "default", "p"], "index": 2}
        assert not profiles.exists("p")
        assert profiles.current() == "default"
        assert window.windowTitle() == "PBRenamer"

    def test_delete_never_offers_hidden(self, window, monkeypatch):
        profiles.create(".hidden")
        profiles.create("p")
        window._switch_profile(".hidden")
        seen = self._delete(window, monkeypatch, "p", QMessageBox.StandardButton.Yes)
        assert seen == {"names": ["default", "p"], "index": 0}
        assert profiles.exists(".hidden")
        assert profiles.current() == ".hidden"

    @pytest.mark.parametrize("is_default", [True, False])
    def test_delete_warns_about_default(self, window, monkeypatch, is_default):
        profiles.create("p")
        if is_default:
            profiles.set_default("p")
        questions = []

        def question(_parent, _title, text, *_a, **_k):
            questions.append(text)
            return QMessageBox.StandardButton.Yes

        monkeypatch.setattr(QInputDialog, "getItem", lambda *a: ("p", True))
        monkeypatch.setattr(QMessageBox, "question", question)
        window._ui.actionProfileDelete.trigger()
        assert not profiles.exists("p")
        assert ("--profile" in questions[0]) is is_default
        assert profiles.get_default() == ("p" if is_default else "")

    def test_delete_other(self, window, monkeypatch):
        profiles.create("p")
        self._delete(window, monkeypatch, "p", QMessageBox.StandardButton.Yes)
        assert not profiles.exists("p")

    def test_delete_declined(self, window, monkeypatch):
        profiles.create("p")
        self._delete(window, monkeypatch, "p", QMessageBox.StandardButton.No)
        assert profiles.exists("p")

    def test_delete_cancelled(self, window, monkeypatch):
        profiles.create("p")
        self._delete(window, monkeypatch, "p", None, ok=False)
        assert profiles.exists("p")

    def _rename(self, window, monkeypatch, name, ok=True):
        seen = []

        def get_text(_parent, _title, _label, _mode, text):
            seen.append(text)
            return name, ok

        monkeypatch.setattr(QInputDialog, "getText", get_text)
        window._ui.actionProfileRename.trigger()
        return seen

    def test_rename_current(self, window, monkeypatch):
        PatternPresets().add_replace("kept")
        seen = self._rename(window, monkeypatch, " photos ")
        assert seen == ["default"]
        assert profiles.list_profiles() == ["photos"]
        assert profiles.current() == "photos"
        assert window.windowTitle() == "PBRenamer [photos]"
        assert "photos" in window.statusBar().currentMessage()
        # Presets follow the renamed directory
        assert window._ui.cmbPatternDest.findText("kept") >= 0
        assert window._presets._dir.parent == profiles.profile_dir("photos")

    @pytest.mark.parametrize(("name", "ok"), [("default", True), ("x", False)])
    def test_rename_unchanged(self, window, monkeypatch, name, ok):
        self._rename(window, monkeypatch, name, ok)
        assert profiles.list_profiles() == ["default"]

    @pytest.mark.parametrize("name", [".x", "a.b", "p", "-p", "a b"])
    def test_rename_rejected(self, window, monkeypatch, name):
        profiles.create("p")
        profiles.create("-p")
        warnings = []
        monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a))
        self._rename(window, monkeypatch, name)
        assert warnings
        assert profiles.list_profiles(include_hidden=True) == ["-p", "default", "p"]
        assert profiles.current() == "default"

    def test_rename_hiding_last_visible_rejected(self, window, monkeypatch):
        warnings = []
        monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a))
        self._rename(window, monkeypatch, "-old")
        assert "last visible" in warnings[0][2]
        assert profiles.list_profiles() == ["default"]

    def test_menu_lists_profiles(self, window):
        profiles.create("b")
        profiles.create(".h")
        window._profile_menu._build_profile_menu()
        names = [a.text() for a in window._profile_menu._profile_actions]
        assert names == ["b", "default"]
        assert [a.isChecked() for a in window._profile_menu._profile_actions] == [
            False,
            True,
        ]
        window._switch_profile(".h")
        window._profile_menu._build_profile_menu()
        assert [a.text() for a in window._profile_menu._profile_actions] == [
            ".h",
            "b",
            "default",
        ]
        assert (
            window._ui.menuProfile.actions().count(
                window._profile_menu._profile_actions[0]
            )
            == 1
        )

    def test_menu_action_switches(self, window):
        profiles.create("b")
        window._profile_menu._build_profile_menu()
        window._profile_menu._profile_actions[0].trigger()
        assert profiles.current() == "b"
