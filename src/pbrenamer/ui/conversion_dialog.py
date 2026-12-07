"""Dialog editing the conversion tables of the current profile."""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QBrush, QColor, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QInputDialog,
    QLineEdit,
    QListWidgetItem,
    QMessageBox,
    QTableWidgetItem,
)

from pbrenamer import settings
from pbrenamer.core import conversion
from pbrenamer.resources import path as _resource
from pbrenamer.ui.conversion_dialog_ui import Ui_ConversionDialog
from pbrenamer.ui.geometry_mixin import GeometryMixin

_INVALID_BRUSH = QBrush(QColor("#ffaaaa"))


@dataclass
class _Draft:
    """A table being edited: rows may hold duplicates or empty matches."""

    case: bool = False
    error: bool = True
    rows: list[list[str]] = field(default_factory=list)

    @classmethod
    def from_raw(cls, table: conversion.RawTable) -> _Draft:
        return cls(
            case=table.case,
            error=table.error,
            rows=[[k, v] for k, v in table.rows],
        )

    def to_table(self) -> conversion.ConversionTable:
        return conversion.ConversionTable(
            case=self.case, error=self.error, entries=dict(self.rows)
        )

    def invalid_rows(self) -> set[int]:
        """Rows with an empty match, or whose match duplicates another row."""
        keys: dict[str, list[int]] = {}
        invalid: set[int] = set()
        for i, (match, _value) in enumerate(self.rows):
            if not match:
                invalid.add(i)
                continue
            keys.setdefault(conversion.match_key(match, self.case), []).append(i)
        for rows in keys.values():
            if len(rows) > 1:
                invalid.update(rows)
        return invalid


class ConversionDialog(GeometryMixin, QDialog):
    """Edit the conversion tables; saved on OK only, when every table is valid.

    *loaded* is the content of the file (read here when not given).  When it
    had problems, the editor shows what could be read, duplicates included,
    and saving keeps the previous file as a ``.bak`` copy.
    """

    def __init__(
        self,
        window_state,
        parent=None,
        loaded: conversion.LoadResult | None = None,
    ) -> None:
        super().__init__(parent)
        self._ui = Ui_ConversionDialog()
        self._ui.setupUi(self)
        self._init_geometry(window_state, "conversion_dialog")

        if loaded is None:
            loaded = settings.load_conversion_tables()
        self._backup_on_save = bool(loaded.problems)
        self._drafts: dict[str, _Draft] = {
            name: _Draft.from_raw(table) for name, table in loaded.tables.items()
        }
        self._current: str | None = None
        self._loading = False
        self._warning_icon = QIcon(_resource("warning.svg"))

        self._ui.btnTableAdd.setIcon(QIcon(_resource("add.svg")))
        self._ui.btnTableRename.setIcon(QIcon(_resource("edit.svg")))
        self._ui.btnTableDelete.setIcon(QIcon(_resource("delete.svg")))
        self._ui.btnEntryAdd.setIcon(QIcon(_resource("add.svg")))
        self._ui.btnEntryRemove.setIcon(QIcon(_resource("remove.svg")))

        self._ui.btnTableAdd.clicked.connect(self._on_table_add)
        self._ui.btnTableRename.clicked.connect(self._on_table_rename)
        self._ui.btnTableDelete.clicked.connect(self._on_table_delete)
        self._ui.lstTables.currentTextChanged.connect(self._on_table_selected)
        self._ui.chkCase.toggled.connect(self._on_case_toggled)
        self._ui.chkError.toggled.connect(self._on_error_toggled)
        self._ui.tblEntries.itemChanged.connect(self._on_item_changed)
        self._ui.btnEntryAdd.clicked.connect(self._on_entry_add)
        self._ui.btnEntryRemove.clicked.connect(self._on_entry_remove)

        remove_action = QAction(self._ui.tblEntries)
        remove_action.setShortcut(QKeySequence(QKeySequence.StandardKey.Delete))
        remove_action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        remove_action.triggered.connect(self._on_entry_remove)
        self._ui.tblEntries.addAction(remove_action)

        self._ui.buttonBox.accepted.connect(self._on_accept)
        self._ui.buttonBox.rejected.connect(self.reject)

        self._reload_table_list(next(iter(self._drafts), None))

    # ── Tables ────────────────────────────────────────────────────────────────

    def _reload_table_list(self, select: str | None) -> None:
        self._ui.lstTables.blockSignals(True)
        self._ui.lstTables.clear()
        for name in self._drafts:
            self._ui.lstTables.addItem(QListWidgetItem(name))
        self._ui.lstTables.blockSignals(False)
        if select is not None:
            matches = self._ui.lstTables.findItems(
                select, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchCaseSensitive
            )
            if matches:
                self._ui.lstTables.setCurrentItem(matches[0])
        self._on_table_selected(select or "")

    def _ask_name(self, title: str, text: str = "") -> str | None:
        """Ask for a table name until it is valid and free; None if cancelled.

        *text* is the current name when renaming: keeping it is allowed.
        """
        original = text
        while True:
            name, ok = QInputDialog.getText(
                self,
                title,
                _("Table name (letters and digits, starting with a letter):"),
                QLineEdit.EchoMode.Normal,
                text,
            )
            if not ok:
                return None
            name = name.strip()
            if not conversion.is_valid_name(name):
                QMessageBox.warning(
                    self,
                    title,
                    _("“{name}” is not a valid table name.").format(name=name),
                )
            elif name != original and name in self._drafts:
                QMessageBox.warning(
                    self,
                    title,
                    _("A table named “{name}” already exists.").format(name=name),
                )
            else:
                return name
            text = name

    def _on_table_add(self) -> None:
        name = self._ask_name(_("New Table"))
        if name is None:
            return
        self._drafts[name] = _Draft()
        self._reload_table_list(name)

    def _on_table_rename(self) -> None:
        old = self._current
        if old is None:
            return
        name = self._ask_name(_("Rename Table"), old)
        if name is None or name == old:
            return
        self._drafts = {
            (name if key == old else key): draft for key, draft in self._drafts.items()
        }
        self._reload_table_list(name)

    def _on_table_delete(self) -> None:
        name = self._current
        if name is None:
            return
        answer = QMessageBox.question(
            self,
            _("Delete Table"),
            _("Delete the table “{name}”?").format(name=name),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        names = list(self._drafts)
        index = names.index(name)
        del self._drafts[name]
        names.remove(name)
        self._reload_table_list(names[min(index, len(names) - 1)] if names else None)

    def _on_table_selected(self, name: str) -> None:
        self._current = name if name in self._drafts else None
        draft = self._drafts.get(name)
        self._ui.grpTable.setEnabled(draft is not None)
        self._ui.btnTableRename.setEnabled(draft is not None)
        self._ui.btnTableDelete.setEnabled(draft is not None)
        self._loading = True
        try:
            self._ui.grpTable.setTitle(name if draft is not None else _("Table"))
            self._ui.chkCase.setChecked(draft.case if draft else False)
            self._ui.chkError.setChecked(draft.error if draft else True)
            table = self._ui.tblEntries
            table.setRowCount(0)
            for match, value in draft.rows if draft else []:
                row = table.rowCount()
                table.insertRow(row)
                table.setItem(row, 0, QTableWidgetItem(match))
                table.setItem(row, 1, QTableWidgetItem(value))
        finally:
            self._loading = False
        self._refresh_state()

    # ── Options and entries ───────────────────────────────────────────────────

    def _draft(self) -> _Draft | None:
        return self._drafts.get(self._current) if self._current else None

    def _on_case_toggled(self, checked: bool) -> None:
        draft = self._draft()
        if draft is None or self._loading:
            return
        draft.case = checked
        self._refresh_state()

    def _on_error_toggled(self, checked: bool) -> None:
        draft = self._draft()
        if draft is None or self._loading:
            return
        draft.error = checked

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        draft = self._draft()
        if draft is None or self._loading:
            return
        draft.rows[item.row()][item.column()] = item.text()
        self._refresh_state()

    def _on_entry_add(self) -> None:
        draft = self._draft()
        if draft is None:
            return
        draft.rows.append(["", ""])
        table = self._ui.tblEntries
        self._loading = True
        try:
            row = table.rowCount()
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(""))
            table.setItem(row, 1, QTableWidgetItem(""))
        finally:
            self._loading = False
        self._refresh_state()
        table.setCurrentCell(row, 0)
        table.editItem(table.item(row, 0))

    def _on_entry_remove(self) -> None:
        draft = self._draft()
        if draft is None:
            return
        table = self._ui.tblEntries
        rows = sorted({index.row() for index in table.selectedIndexes()}, reverse=True)
        self._loading = True
        try:
            for row in rows:
                table.removeRow(row)
                del draft.rows[row]
        finally:
            self._loading = False
        self._refresh_state()

    # ── Validation ────────────────────────────────────────────────────────────

    def _invalid_tables(self) -> set[str]:
        return {name for name, draft in self._drafts.items() if draft.invalid_rows()}

    def _refresh_state(self) -> None:
        """Highlight invalid entries and tables; enable OK only when all are valid."""
        draft = self._draft()
        invalid_rows = draft.invalid_rows() if draft else set()
        table = self._ui.tblEntries
        self._loading = True
        try:
            for row in range(table.rowCount()):
                for col in range(table.columnCount()):
                    item = table.item(row, col)
                    if item is not None:
                        item.setBackground(
                            _INVALID_BRUSH if row in invalid_rows else QBrush()
                        )
        finally:
            self._loading = False

        invalid_tables = self._invalid_tables()
        for i in range(self._ui.lstTables.count()):
            item = self._ui.lstTables.item(i)
            item.setIcon(
                self._warning_icon if item.text() in invalid_tables else QIcon()
            )

        if invalid_rows:
            self._ui.lblStatus.setText(
                _("Highlighted entries are empty or match the same text.")
            )
        elif invalid_tables:
            self._ui.lblStatus.setText(
                _("Other tables have invalid entries: {names}").format(
                    names=", ".join(sorted(invalid_tables))
                )
            )
        else:
            self._ui.lblStatus.setText("")
        self._ui.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            not invalid_tables
        )

    def _on_accept(self) -> None:
        if self._invalid_tables():
            return
        settings.set_conversion_tables(
            {name: draft.to_table() for name, draft in self._drafts.items()},
            backup=self._backup_on_save,
        )
        self.accept()
