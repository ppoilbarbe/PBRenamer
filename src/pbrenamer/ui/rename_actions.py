"""Preview, rename, renumber and undo: the work behind the action bar."""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QMainWindow, QMessageBox, QTreeWidgetItem

from pbrenamer import profiles
from pbrenamer.core import filetools
from pbrenamer.core.undo import RenameEntry, UndoError, UndoManager
from pbrenamer.ui.action_bar import ActionBar
from pbrenamer.ui.file_list import FileListController, PreviewEntry
from pbrenamer.ui.option_bar import OptionBar
from pbrenamer.ui.progress import FileProgress
from pbrenamer.ui.rule_panel_pattern import PatternRulePanel
from pbrenamer.ui.rule_panel_schema import SchemaRulePanel

_log = logging.getLogger(__name__)


class RenameActions(QObject):
    """Compute the previews with the rule of the active tab, and perform the
    renames and their undo."""

    status_message = Signal(str)
    # The folder shown was removed because a rename left it empty.
    current_dir_removed = Signal()

    def __init__(
        self,
        ui,
        files: FileListController,
        pattern: PatternRulePanel,
        schema: SchemaRulePanel,
        options: OptionBar,
        undo: UndoManager,
        actions: ActionBar,
        parent: QMainWindow,
    ) -> None:
        super().__init__(parent)
        self._ui = ui
        self._files = files
        self._pattern = pattern
        self._schema = schema
        self._options = options
        self._undo = undo
        self._actions = actions
        self._window = parent

    def preview(self) -> None:
        """Show the new names given by the rule of the active tab."""
        if not self._files.current_dir or not self._options.mode_enabled():
            return
        items = self._files.active_items()
        panel = self._schema if self._options.schema_mode() else self._pattern
        orphans = self._schema_orphans()
        kept: list[QTreeWidgetItem] = []
        skipped: list[tuple[QTreeWidgetItem, PreviewEntry]] = []
        for item in items:
            path = item.data(0, Qt.ItemDataRole.UserRole)
            if path in orphans:
                note = _("⚠ orphan sidecar, not renamed")
            elif self._schema_dir_skipped(path):
                note = _("⚠ directory, not renamed")
            else:
                kept.append(item)
                continue
            skipped.append((item, PreviewEntry(note, skipped=True)))
        entries = panel.preview(
            [item.data(0, Qt.ItemDataRole.UserRole) for item in kept],
            self._files.sidecar_followers(),
        )
        if entries is None:
            if self._options.schema_mode():
                self._files.clear_preview()
            return
        self._files.show_previews(
            kept + [item for item, _note in skipped],
            entries + [note for _item, note in skipped],
        )

    def _schema_dir_skipped(self, path: str) -> bool:
        """Schema mode: directories are left alone unless the profile
        allows renaming them."""
        return (
            self._options.schema_mode()
            and not self._schema.rename_dirs()
            and os.path.isdir(path)
        )

    def _schema_orphans(self) -> set[str]:
        """Schema mode: the orphan sidecars are left alone (numbered like a
        base file, they would get attached to another file)."""
        if not self._options.schema_mode():
            return set()
        return self._files.listed_orphan_sidecars()

    def _execute(self, pairs: list[tuple[str, str]], title: str) -> bool:
        """Rename *pairs* all or nothing, record the undo entry and reload
        the list, selecting the renamed files still listed (else the row
        that followed them); on failure show why under *title*.  Return
        True on success."""
        next_path = self._files.next_path_after([src for src, _dst in pairs])
        options = profiles.load()["files"]
        try:
            result = filetools.execute_renames(
                pairs,
                prune=options["prune_dirs_on_rename"],
                prune_ancestors=options["prune_parent_dirs"],
            )
        except filetools.RenameError as exc:
            _log.warning("Rename refused or rolled back: %s", exc)
            if exc.conflicts:
                detail = "\n".join(
                    f"{os.path.basename(src)} → {dst}" for src, dst in exc.conflicts
                )
                message = _("Target(s) already taken:") + "\n" + detail
            else:
                message = str(exc)
            QMessageBox.warning(
                self._window,
                title,
                _("Nothing was renamed.") + "\n\n" + message,
                QMessageBox.StandardButton.Ok,
            )
            self._files.clear_preview()
            self._files.reload()
            self._ui.tblFiles.setFocus()
            return False
        _log.info("Renamed %d file(s)", len(result.pairs))
        self._undo.add(RenameEntry.from_result(result))
        self._actions.refresh_undo()
        # The reload and the new selection each request an auto-preview:
        # hold them, then compute it once for the final selection.
        with self._actions.auto_preview_held():
            self._files.clear_preview()
            current = self._files.current_dir
            if current and not os.path.isdir(current):
                self.current_dir_removed.emit()
            self._files.reload()
            self._files.select_after_change(
                [dst for _src, dst in result.pairs], next_path
            )
        # The Rename button had the focus: give it back to the list, so the
        # selection is shown as active and the keyboard acts on it.
        self._ui.tblFiles.setFocus()
        self._actions.request_auto_preview()
        self.status_message.emit(_("{n} file(s) renamed.").format(n=len(result.pairs)))
        return True

    def rename(self) -> None:
        """Rename the files shown with a new name."""
        renames = self._files.pending_renames()
        if not renames:
            return

        _log.info("Renaming %d file(s)", len(renames))
        if self._execute(renames, _("Rename errors")):
            if self._options.schema_mode():
                self._schema.record_history()
                self._schema.save_dest()
            else:
                self._pattern.record_history()

    def renumber(self) -> None:
        """Schema mode: number the files again from 1, after confirmation."""
        if not self._files.current_dir or not self._options.mode_enabled():
            return
        orphans = self._schema_orphans()
        paths = [
            path
            for item in self._files.active_items()
            if (path := item.data(0, Qt.ItemDataRole.UserRole)) not in orphans
            and not self._schema_dir_skipped(path)
        ]
        pairs = self._schema.renumber_plan(paths, self._files.sidecar_followers())
        if pairs is None:
            QMessageBox.warning(
                self._window,
                _("Renumber"),
                self._schema.lblMessage.text(),
                QMessageBox.StandardButton.Ok,
            )
            return
        if not pairs:
            self.status_message.emit(_("Files are already correctly numbered."))
            return
        reply = QMessageBox.question(
            self._window,
            _("Confirm renumber"),
            _("Renumber {n} file(s) starting from 1?").format(n=len(pairs)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        _log.info("Renumbering %d file(s)", len(pairs))
        if self._execute(pairs, _("Renumber errors")):
            self._schema.record_history()

    def undo(self) -> None:
        """Undo the last batch of the undo stack."""
        _log.info("Undoing last batch")
        total = self._undo.next_content_files()
        try:
            with FileProgress(self._window, _("Undoing…"), total) as progress:
                self._undo.undo(progress.step if total else None)
        except UndoError as exc:
            _log.warning("Undo failed: %s", exc)
            QMessageBox.warning(
                self._window,
                _("Undo errors"),
                str(exc),
                QMessageBox.StandardButton.Ok,
            )
        self._actions.refresh_undo()
        self._files.reload()
        self._ui.tblFiles.setFocus()
