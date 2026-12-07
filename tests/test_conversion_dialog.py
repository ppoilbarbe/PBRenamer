"""Tests for the Conversion Tables dialog."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QDialogButtonBox, QInputDialog, QMessageBox

from pbrenamer import settings
from pbrenamer.core.conversion import ConversionTable
from pbrenamer.ui.conversion_dialog import ConversionDialog


@pytest.fixture
def window_state():
    ws = MagicMock()
    ws.load_geometry.return_value = None
    return ws


@pytest.fixture
def make_dialog(qtbot, window_state):
    def make() -> ConversionDialog:
        dlg = ConversionDialog(window_state)
        qtbot.addWidget(dlg)
        return dlg

    return make


def _ok(dlg) -> bool:
    return dlg._ui.buttonBox.button(QDialogButtonBox.StandardButton.Ok).isEnabled()


def _set_cell(dlg, row: int, col: int, text: str) -> None:
    dlg._ui.tblEntries.item(row, col).setText(text)


def _add_entry(dlg, match: str, value: str) -> None:
    dlg._on_entry_add()
    row = dlg._ui.tblEntries.rowCount() - 1
    _set_cell(dlg, row, 0, match)
    _set_cell(dlg, row, 1, value)


def _answer_names(monkeypatch, *names: str) -> None:
    answers = iter([(n, True) for n in names] + [("", False)])
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: next(answers))


def test_loads_tables_of_profile(make_dialog):
    settings.set_conversion_tables(
        {"months": ConversionTable(case=True, entries={"January": "01"})}
    )
    dlg = make_dialog()
    assert dlg._ui.lstTables.count() == 1
    assert dlg._ui.chkCase.isChecked()
    assert dlg._ui.tblEntries.item(0, 0).text() == "January"
    assert _ok(dlg)


def test_no_table_disables_editor(make_dialog):
    dlg = make_dialog()
    assert not dlg._ui.grpTable.isEnabled()
    assert _ok(dlg)


def test_add_table_and_save(make_dialog, monkeypatch):
    _answer_names(monkeypatch, "months")
    dlg = make_dialog()
    dlg._on_table_add()
    assert dlg._ui.chkError.isChecked() and not dlg._ui.chkCase.isChecked()
    _add_entry(dlg, "January", "01")
    dlg._ui.buttonBox.button(QDialogButtonBox.StandardButton.Ok).click()
    assert settings.get_conversion_tables() == {
        "months": ConversionTable(entries={"January": "01"})
    }


def test_cancel_saves_nothing(make_dialog, monkeypatch):
    _answer_names(monkeypatch, "months")
    dlg = make_dialog()
    dlg._on_table_add()
    dlg._ui.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).click()
    assert settings.get_conversion_tables() == {}


def test_invalid_name_refused(make_dialog, monkeypatch):
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a))
    _answer_names(monkeypatch, "2bad", "good")
    dlg = make_dialog()
    dlg._on_table_add()
    assert len(warnings) == 1
    assert list(dlg._drafts) == ["good"]


def test_existing_name_refused(make_dialog, monkeypatch):
    settings.set_conversion_tables({"t": ConversionTable()})
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a))
    _answer_names(monkeypatch, "t")
    dlg = make_dialog()
    dlg._on_table_add()
    assert len(warnings) == 1
    assert list(dlg._drafts) == ["t"]


def test_rename_table(make_dialog, monkeypatch):
    settings.set_conversion_tables({"a": ConversionTable(), "b": ConversionTable()})
    _answer_names(monkeypatch, "c")
    dlg = make_dialog()
    dlg._on_table_rename()
    assert list(dlg._drafts) == ["c", "b"]


def test_delete_table(make_dialog, monkeypatch):
    settings.set_conversion_tables({"a": ConversionTable(), "b": ConversionTable()})
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes
    )
    dlg = make_dialog()
    dlg._on_table_delete()
    assert list(dlg._drafts) == ["b"]
    assert dlg._current == "b"


def test_duplicate_disables_ok(make_dialog):
    settings.set_conversion_tables({"t": ConversionTable(entries={"Février": "02"})})
    dlg = make_dialog()
    _add_entry(dlg, "fevrier", "2")
    assert not _ok(dlg)
    _set_cell(dlg, 1, 0, "mars")
    assert _ok(dlg)


def test_case_option_toggles_duplicates(make_dialog):
    settings.set_conversion_tables({"t": ConversionTable(entries={"Février": "02"})})
    dlg = make_dialog()
    _add_entry(dlg, "fevrier", "2")
    assert not _ok(dlg)
    dlg._ui.chkCase.setChecked(True)
    assert _ok(dlg)
    dlg._ui.chkCase.setChecked(False)
    assert not _ok(dlg)


def test_empty_match_disables_ok(make_dialog):
    settings.set_conversion_tables({"t": ConversionTable()})
    dlg = make_dialog()
    dlg._on_entry_add()
    assert not _ok(dlg)
    dlg._ui.tblEntries.selectRow(0)
    dlg._on_entry_remove()
    assert _ok(dlg)


def test_invalid_other_table_keeps_ok_disabled(make_dialog):
    settings.set_conversion_tables({"a": ConversionTable(), "b": ConversionTable()})
    dlg = make_dialog()
    _add_entry(dlg, "x", "1")
    _add_entry(dlg, "X", "2")
    dlg._ui.lstTables.setCurrentRow(1)
    assert dlg._current == "b"
    assert not _ok(dlg)
    assert "a" in dlg._ui.lblStatus.text()


def _write_tables(text: str):
    path = settings.conversion_tables_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_invalid_file_loaded_with_duplicates(make_dialog):
    _write_tables('{"test13": {"lookup_table": {"january": "Jan", "January": "01"}}}')
    dlg = make_dialog()
    assert dlg._ui.tblEntries.rowCount() == 2
    assert not _ok(dlg)


def test_fixing_invalid_file_keeps_backup(make_dialog):
    text = '{"test13": {"lookup_table": {"january": "Jan", "January": "01"}}}'
    path = _write_tables(text)
    dlg = make_dialog()
    dlg._ui.chkCase.setChecked(True)
    dlg._ui.buttonBox.button(QDialogButtonBox.StandardButton.Ok).click()
    assert path.with_name(path.name + ".bak").read_text("utf-8") == text
    loaded = settings.load_conversion_tables()
    assert loaded.problems == []
    assert loaded.usable_tables()["test13"].case


def test_valid_file_saved_without_backup(make_dialog):
    path = _write_tables('{"t": {"lookup_table": {"a": "b"}}}')
    dlg = make_dialog()
    dlg._ui.buttonBox.button(QDialogButtonBox.StandardButton.Ok).click()
    assert not path.with_name(path.name + ".bak").exists()
