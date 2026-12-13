"""Main application window."""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QDir, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileSystemModel,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QTreeWidgetItem,
)

import pbrenamer.settings as _cfg
from pbrenamer import i18n, profiles
from pbrenamer.core import conversion, filetools
from pbrenamer.core.trash import SessionTrash
from pbrenamer.core.undo import RenameEntry, UndoError, UndoManager
from pbrenamer.platform import system_bookmarks
from pbrenamer.resources import path as _resource
from pbrenamer.ui.about_dialog import AboutDialog
from pbrenamer.ui.action_bar import ActionBar
from pbrenamer.ui.conversion_dialog import ConversionDialog
from pbrenamer.ui.file_actions import FileActions
from pbrenamer.ui.file_list import FileListController, PreviewEntry
from pbrenamer.ui.history_dialog import HistoryDialog
from pbrenamer.ui.keyboard_help import keyboard_html
from pbrenamer.ui.main_window_ui import OPEN_FOLDER_KEYS, Ui_MainWindow
from pbrenamer.ui.pattern_help import PatternHelpDialog
from pbrenamer.ui.presets import PatternPresets
from pbrenamer.ui.profile_dialog import ProfileDialog
from pbrenamer.ui.progress import FileProgress
from pbrenamer.ui.rule_panel_pattern import PatternRulePanel, resolve_extension_mode
from pbrenamer.ui.rule_panel_schema import SchemaRulePanel
from pbrenamer.ui.settings_dialog import SettingsDialog
from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog, ask_shortcut_name
from pbrenamer.ui.sidecar_dialog import SidecarDialog
from pbrenamer.ui.undo_stack_dialog import UndoStackDialog
from pbrenamer.ui.v1_cleanup import offer_v1_cleanup
from pbrenamer.ui.widgets import apply_button_icon_size
from pbrenamer.ui.window_state import WindowState

_log = logging.getLogger(__name__)

_PATTERN_TAB, _SCHEMA_TAB = 0, 1
_TAB_OF_MODE = {"pattern": _PATTERN_TAB, "schema": _SCHEMA_TAB}


def _nearest_existing_dir(path: str) -> str | None:
    """Return *path* if it is a directory, else its nearest existing parent,
    up to the root of the disk; None when not even the root exists (a
    removed drive)."""
    path = os.path.abspath(path)
    while not os.path.isdir(path):
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent
    return path


def _open_folder(path: str) -> None:
    """Show *path* in the platform's file manager."""
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class MainWindow(QMainWindow):
    """Top-level window for PBRenamer.

    Wires together the file list, the rule panels (Pattern and Schema tabs)
    and the action bar, and owns the directory tree, the menus, the current
    profile and the window state.
    """

    def __init__(
        self, start_dir: str | None = None, start_file: str | None = None
    ) -> None:
        """*start_file*, a file of *start_dir*, is selected once listed."""
        super().__init__()
        self._ui = Ui_MainWindow()
        self._ui.setupUi(self)

        self._undo = UndoManager()
        self._trash = SessionTrash(_cfg.cache_home() / "trash")
        self._trash.cleanup_stale()
        self._presets = PatternPresets()
        self._window_state = WindowState()
        self._keyboard_help: PatternHelpDialog | None = None
        self._undo_stack_dialog: UndoStackDialog | None = None
        self._geometry_restored = False

        self._schema = SchemaRulePanel(self._ui.tabSchema)
        self._ui.tabSchema.layout().addWidget(self._schema)
        self._files = FileListController(self._ui, self._undo, self._window_state, self)
        # Extension and sidecar modes of the Pattern tab while the toolbar
        # shows those of the Schema tab; None while it shows its own.
        self._pattern_values: tuple[str, bool] | None = None
        # Like the Pattern tab, the schema rule reads the extension mode in
        # the toolbar, which shows the values of the active tab.
        self._schema.set_extension_mode_source(self._ui.cmbExtensionMode.currentData)
        self._pattern = PatternRulePanel(
            self._ui, self._presets, self._window_state, self._files, self
        )
        self._actions = ActionBar(self._ui, self._undo, self)
        self._file_actions = FileActions(
            self._ui, self._files, self._undo, self._window_state, self, self._trash
        )
        self._profile_actions: list = []

        self._ui.tabRules.setCurrentIndex(_TAB_OF_MODE[profiles.load()["mode"]])
        self._setup_directory_tree()
        self._connect_signals()
        self._apply_mode_state()
        self._files.apply_display()
        apply_button_icon_size(self)
        self._update_title()
        self._ui.splitterMain.setSizes([220, 880])
        self._ui.splitterRight.setSizes([380, 200])
        if _cfg.get_restore_toolbar_state():
            self._restore_toolbar_state()
        if start_dir:
            initial_dir = start_dir
        elif _cfg.get_restore_last_dir():
            initial_dir = _cfg.get_last_dir() or os.getcwd()
        else:
            initial_dir = os.getcwd()
        QTimer.singleShot(0, lambda: self._startup_navigate(initial_dir))
        if start_file:
            QTimer.singleShot(0, lambda: self._select_start_file(start_file))
        QTimer.singleShot(0, lambda: offer_v1_cleanup(self))
        QTimer.singleShot(0, self._check_conversion_tables)

    # ── Initial setup ─────────────────────────────────────────────────────────

    def _setup_directory_tree(self) -> None:
        self._fs_model = QFileSystemModel(self)
        root_idx = self._fs_model.setRootPath(QDir.rootPath())
        self._fs_model.setFilter(QDir.Filter.AllDirs | QDir.Filter.NoDotAndDotDot)
        self._ui.treeDirectory.setModel(self._fs_model)
        self._ui.treeDirectory.setRootIndex(root_idx)
        for col in range(1, self._fs_model.columnCount()):
            self._ui.treeDirectory.hideColumn(col)
        # Directory to keep centred while QFileSystemModel is still loading.
        self._pending_reveal: str | None = None
        self._reveal_timer = QTimer(self)
        self._reveal_timer.setSingleShot(True)
        self._reveal_timer.setInterval(20)
        self._reveal_timer.timeout.connect(self._reveal_pending)
        self._fs_model.rowsInserted.connect(
            lambda parent, *_: self._on_fs_rows_changed([parent])
        )
        self._fs_model.layoutChanged.connect(
            lambda parents=(), *_: self._on_fs_rows_changed(parents)
        )
        tree = self._ui.treeDirectory
        tree.pressed.connect(self._cancel_reveal)
        tree.verticalScrollBar().actionTriggered.connect(self._cancel_reveal)

    def _startup_navigate(self, path: str) -> None:
        """Navigate to *path* at startup, loading the file list even when the
        QFileSystemModel hasn't populated the index for *path* yet (deep paths
        are loaded lazily in background threads; index() returns invalid until
        each ancestor has been fetched, so selectionChanged never fires and
        the file list is never reloaded).  Fall back to a direct assignment.

        When *path* no longer exists, its nearest existing parent is shown."""
        existing = _nearest_existing_dir(path)
        if existing is None:
            _log.warning("Start directory not found: %s", path)
            return
        missing = existing != os.path.abspath(path)
        if missing:
            _log.info("Start directory %s not found, showing %s", path, existing)
        requested, path = path, existing
        self._navigate_to(path)
        if os.path.isdir(path) and self._files.current_dir != path:
            self._files.set_directory(path)
        if missing:
            # After the listing, whose item count would replace the message.
            self.statusBar().showMessage(
                _("“{path}” does not exist.").format(path=requested)
            )

    def open_path(self, path: str) -> None:
        """Show *path* as if given on the command line: a folder, or a file
        selected in its folder.  Used for the paths the system asks to open
        (macOS Finder), at launch or while running.

        Deferred, so that at launch it comes after the startup navigation
        already queued by __init__ instead of being overridden by it."""
        directory, file = filetools.split_start_path(path)
        if directory is None:
            return
        QTimer.singleShot(0, lambda: self._open_path_now(directory, file))

    def _open_path_now(self, directory: str, file: str | None) -> None:
        self._startup_navigate(directory)
        if file:
            self._select_start_file(file)
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def _select_start_file(self, path: str) -> None:
        """Select the file given on the command line, as if clicked; when it
        is not listed (list mode, filter), say so and select nothing."""
        if self._files.select_paths([path]):
            _log.info("Start file selected: %s", path)
            # Give the focus to the list, so the selection is shown as active
            # (not greyed) and the keyboard acts on it.
            self._ui.tblFiles.setFocus()
            return
        _log.warning("Start file not listed: %s", path)
        self.statusBar().showMessage(
            _("“{name}” is not in the file list.").format(name=os.path.basename(path))
        )

    def _leave_removed_dir(self) -> None:
        """The folder shown no longer exists (removed because a deletion or a
        rename or a move left it empty): show its nearest existing parent."""
        current = self._files.current_dir
        if not current or os.path.isdir(current):
            return
        existing = _nearest_existing_dir(current)
        if existing is None:
            return
        _log.info("Folder %s removed, showing %s", current, existing)
        self._startup_navigate(existing)

    def _navigate_to(self, path: str) -> None:
        if not os.path.isdir(path):
            return
        idx = self._fs_model.index(path)
        self._ui.treeDirectory.setCurrentIndex(idx)
        self._ui.treeDirectory.scrollTo(idx)
        self._ui.treeDirectory.expand(idx)
        # Its ancestors are fetched asynchronously: rows inserted (and sorted)
        # above it afterwards push it out of view.  Keep it centred until the
        # model settles or the user takes over the tree.
        self._pending_reveal = self._fs_model.filePath(idx)

    def _on_fs_rows_changed(self, parents) -> None:
        target = self._pending_reveal
        if target is None:
            return
        if not parents:  # layoutChanged without hint: may affect anything
            self._reveal_timer.start()
            return
        for parent in parents:
            loaded = self._fs_model.filePath(parent)
            if target.startswith(loaded.rstrip("/") + "/"):
                self._reveal_timer.start()
                return

    def _reveal_pending(self) -> None:
        if self._pending_reveal is None:
            return
        tree = self._ui.treeDirectory
        idx = self._fs_model.index(self._pending_reveal)
        if not idx.isValid() or idx != tree.currentIndex():
            self._pending_reveal = None
            return
        tree.scrollTo(idx, QAbstractItemView.ScrollHint.PositionAtCenter)

    def _cancel_reveal(self, *_) -> None:
        self._pending_reveal = None
        self._reveal_timer.stop()

    def _connect_signals(self) -> None:
        self._ui.actionOpenCurrentFolder.triggered.connect(self._on_open_current_folder)

        sel_model = self._ui.treeDirectory.selectionModel()
        sel_model.selectionChanged.connect(lambda *_: self._on_directory_selected())

        # Components
        self._actions.preview_requested.connect(self._on_preview)
        self._actions.clear_requested.connect(self._files.clear_preview)
        self._actions.undo_requested.connect(self._on_undo)
        self._actions.rename_requested.connect(self._on_rename)
        self._ui.btnRenumber.clicked.connect(self._on_renumber)
        self._ui.actionRenumber.triggered.connect(self._on_renumber)
        self._ui.tabRules.currentChanged.connect(self._on_mode_changed)
        self._ui.cmbExtensionMode.currentIndexChanged.connect(
            self._on_toolbar_mode_value_changed
        )
        self._ui.chkSidecarMode.toggled.connect(self._on_toolbar_mode_value_changed)
        self._ui.chkThumbnails.toggled.connect(self._on_thumbnails_toggled)
        self._ui.chkDates.toggled.connect(self._on_dates_toggled)
        self._pattern.edited.connect(self._actions.schedule_preview)
        self._pattern.changed.connect(self._actions.request_auto_preview)
        self._schema.edited.connect(self._actions.schedule_preview)
        self._schema.edited.connect(self._update_renumber_button)
        self._schema.changed.connect(self._actions.request_auto_preview)
        self._schema.show_dest_requested.connect(self._startup_navigate)
        self._files.files_reloaded.connect(self._schema.update_show_dest)
        self._ui.chkRecursive.toggled.connect(self._schema.set_recursive)
        self._schema.set_recursive(self._ui.chkRecursive.isChecked())
        self._files.files_reloaded.connect(self._on_files_reloaded)
        self._files.selection_changed.connect(self._actions.request_auto_preview)
        self._files.rename_count_changed.connect(self._actions.set_rename_count)
        self._files.rename_count_changed.connect(self._update_renumber_button)
        self._files.undo_stack_changed.connect(self._actions.refresh_undo)
        self._files.current_dir_removed.connect(self._leave_removed_dir)
        self._files.field_requested.connect(self._pattern.insert_field)
        self._file_actions.undo_stack_changed.connect(self._actions.refresh_undo)
        self._file_actions.status_message.connect(self.statusBar().showMessage)
        self._file_actions.current_dir_removed.connect(self._leave_removed_dir)
        self._file_actions.template_accepted.connect(self._on_template_accepted)

        # Menu bar
        self._ui.actionQuit.triggered.connect(self._on_quit)
        self._ui.actionHistory.triggered.connect(self._on_history)
        self._ui.actionUndoStack.triggered.connect(self._on_undo_stack)
        self._ui.actionSidecarFiles.triggered.connect(self._on_sidecar_files)
        self._ui.actionConversionTables.triggered.connect(self._on_conversion_tables)
        self._ui.actionSettings.triggered.connect(self._on_settings)
        self._ui.actionAbout.triggered.connect(self._on_about)
        self._ui.actionKeyboardHelp.triggered.connect(self._on_keyboard_help)
        self._ui.actionUserGuide.triggered.connect(self._on_user_guide)
        self._ui.actionEditShortcuts.triggered.connect(self._on_edit_shortcuts)
        self._ui.menuShortcuts.aboutToShow.connect(self._build_shortcuts_menu)
        self._ui.actionProfileNew.triggered.connect(self._on_profile_new)
        self._ui.actionProfileDuplicate.triggered.connect(self._on_profile_duplicate)
        self._ui.actionProfileRename.triggered.connect(self._on_profile_rename)
        self._ui.actionProfileDelete.triggered.connect(self._on_profile_delete)
        self._ui.actionProfileConfig.triggered.connect(self._on_profile_config)
        self._ui.menuProfile.aboutToShow.connect(self._build_profile_menu)

        # Directory tree context menu
        self._ui.treeDirectory.customContextMenuRequested.connect(
            self._on_tree_context_menu
        )

    # ── Directory selection ───────────────────────────────────────────────────

    def _on_open_current_folder(self) -> None:
        path = self._files.current_dir
        if path and os.path.isdir(path):
            _open_folder(path)

    def _on_directory_selected(self) -> None:
        indexes = self._ui.treeDirectory.selectionModel().selectedIndexes()
        if not indexes:
            return
        path = self._fs_model.filePath(indexes[0])
        if not os.path.isdir(path):
            return
        if path == self._files.current_dir:
            return
        _log.info("Directory selected: %s", path)
        self._files.set_directory(path)

    def _on_files_reloaded(self) -> None:
        count = self._ui.tblFiles.topLevelItemCount()
        self.statusBar().showMessage(
            _("{path} — {n} item(s)").format(path=self._files.current_dir, n=count)
        )
        self._update_renumber_button()
        self._actions.request_auto_preview()

    # ── Rule mode (Pattern / Schema tabs) ─────────────────────────────────────

    def _schema_mode(self) -> bool:
        return self._ui.tabRules.currentIndex() == _SCHEMA_TAB

    def _on_mode_changed(self, index: int) -> None:
        data = profiles.load()
        data["mode"] = "schema" if index == _SCHEMA_TAB else "pattern"
        profiles.save(data)
        _log.info("Rule mode: %s", data["mode"])
        if not self._apply_mode_state() and self._files.current_dir:
            self._files.reload()

    def _on_thumbnails_toggled(self, checked: bool) -> None:
        self._set_display_option("thumbnails", checked)

    def _on_dates_toggled(self, checked: bool) -> None:
        self._set_display_option("date_column", checked)

    def _set_display_option(self, key: str, checked: bool) -> None:
        """Save a display option in the current profile, then apply it."""
        data = profiles.load()
        data["display"][key] = checked
        profiles.save(data)
        self._files.apply_display()

    def _apply_mode_state(self) -> bool:
        """Show the extension and sidecar modes of the active rule mode, and
        enable its controls.  Return True when the file list was reloaded
        (the sidecar mode changed)."""
        schema = self._schema_mode()
        combo = self._ui.cmbExtensionMode
        # The schema replaces the whole name: modifying the extension would
        # lose it.
        combo.model().item(combo.findData("modify")).setEnabled(not schema)
        if schema:
            if self._pattern_values is None:
                self._pattern_values = self._toolbar_mode_values()
            reloaded = self._show_mode_values(
                self._schema.extension_mode(), self._schema.sidecar_mode()
            )
        else:
            reloaded = self._show_pattern_values()
        self._update_renumber_button()
        return reloaded

    def _toolbar_mode_values(self) -> tuple[str, bool]:
        return (
            self._ui.cmbExtensionMode.currentData(),
            self._ui.chkSidecarMode.isChecked(),
        )

    def _show_pattern_values(self) -> bool:
        """Put the extension and sidecar modes of the Pattern tab back in
        the toolbar; return True when the file list was reloaded."""
        if self._pattern_values is None:
            return False
        values, self._pattern_values = self._pattern_values, None
        return self._show_mode_values(*values)

    def _show_mode_values(self, extension_mode: str, sidecar_mode: bool) -> bool:
        """Show *extension_mode* and *sidecar_mode* in the toolbar, without
        the side effects of a user change.  Reload the file list when the
        sidecar mode changes and return True then."""
        combo, check = self._ui.cmbExtensionMode, self._ui.chkSidecarMode
        changed = check.isChecked() != sidecar_mode
        for widget in (combo, check):
            widget.blockSignals(True)
        idx = combo.findData(extension_mode)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        check.setChecked(sidecar_mode)
        for widget in (combo, check):
            widget.blockSignals(False)
        if changed and self._files.current_dir:
            self._files.reload()
            return True
        return False

    def _on_toolbar_mode_value_changed(self) -> None:
        """A change of the extension or sidecar mode while the toolbar shows
        those of the Schema tab is stored in its profile settings."""
        if self._pattern_values is not None:
            self._schema.set_toolbar_values(*self._toolbar_mode_values())

    def _update_renumber_button(self) -> None:
        """Renumber shows with a schema counter and, like Rename, stays
        disabled until a preview is displayed."""
        visible = self._schema_mode() and self._schema.has_counter()
        enabled = any(item.text(1) for item in self._files.all_items())
        for widget in (self._ui.btnRenumber, self._ui.actionRenumber):
            widget.setVisible(visible)
            widget.setEnabled(enabled)

    # ── Preview / Rename / Undo ───────────────────────────────────────────────

    def _on_preview(self) -> None:
        if not self._files.current_dir:
            return
        items = self._files.active_items()
        panel = self._schema if self._schema_mode() else self._pattern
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
            if self._schema_mode():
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
            self._schema_mode()
            and not self._schema.rename_dirs()
            and os.path.isdir(path)
        )

    def _schema_orphans(self) -> set[str]:
        """Schema mode: the orphan sidecars are left alone (numbered like a
        base file, they would get attached to another file)."""
        return self._files.listed_orphan_sidecars() if self._schema_mode() else set()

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
                self,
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
            self._leave_removed_dir()
            self._files.reload()
            self._files.select_after_change(
                [dst for _src, dst in result.pairs], next_path
            )
        # The Rename button had the focus: give it back to the list, so the
        # selection is shown as active and the keyboard acts on it.
        self._ui.tblFiles.setFocus()
        self._actions.request_auto_preview()
        self.statusBar().showMessage(
            _("{n} file(s) renamed.").format(n=len(result.pairs))
        )
        return True

    def _on_rename(self) -> None:
        renames = self._files.pending_renames()
        if not renames:
            return

        _log.info("Renaming %d file(s)", len(renames))
        if self._execute(renames, _("Rename errors")):
            if self._schema_mode():
                self._schema.record_history()
                self._schema.save_dest()
            else:
                self._pattern.record_history()

    def _on_renumber(self) -> None:
        if not self._files.current_dir:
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
                self,
                _("Renumber"),
                self._schema.lblMessage.text(),
                QMessageBox.StandardButton.Ok,
            )
            return
        if not pairs:
            self.statusBar().showMessage(_("Files are already correctly numbered."))
            return
        reply = QMessageBox.question(
            self,
            _("Confirm renumber"),
            _("Renumber {n} file(s) starting from 1?").format(n=len(pairs)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        _log.info("Renumbering %d file(s)", len(pairs))
        if self._execute(pairs, _("Renumber errors")):
            self._schema.record_history()

    def _on_undo(self) -> None:
        _log.info("Undoing last batch")
        total = self._undo.next_content_files()
        try:
            with FileProgress(self, _("Undoing…"), total) as progress:
                self._undo.undo(progress.step if total else None)
        except UndoError as exc:
            _log.warning("Undo failed: %s", exc)
            QMessageBox.warning(
                self,
                _("Undo errors"),
                str(exc),
                QMessageBox.StandardButton.Ok,
            )
        self._actions.refresh_undo()
        self._files.reload()
        self._ui.tblFiles.setFocus()

    # ── Window state (geometry + splitters) ──────────────────────────────────

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._geometry_restored:
            self._geometry_restored = True
            self._restore_window_state()

    def _restore_window_state(self) -> None:
        geo, sm, sr = self._window_state.load()
        if geo is not None:
            x, y, w, h = geo
            _log.debug("MainWindow: restore geometry x=%d y=%d w=%d h=%d", x, y, w, h)
            self.move(x, y)
            self.resize(w, h)
        else:
            _log.debug("MainWindow: no saved geometry, using defaults")
        self._restore_splitters(sm, sr)

    def _restore_splitters(self, sm, sr) -> None:
        if sm is not None:
            _log.debug("MainWindow: restore splitter_main sizes=%s", sm)
            self._ui.splitterMain.setSizes(sm)
        else:
            _log.debug("MainWindow: no saved splitter_main")
        if sr is not None:
            _log.debug("MainWindow: restore splitter_right sizes=%s", sr)
            self._ui.splitterRight.setSizes(sr)
        else:
            _log.debug("MainWindow: no saved splitter_right")

    def closeEvent(self, event) -> None:  # noqa: N802
        self._window_state.save(
            self.x(),
            self.y(),
            self.width(),
            self.height(),
            list(self._ui.splitterMain.sizes()),
            list(self._ui.splitterRight.sizes()),
        )
        self._save_profile_state()
        # Its deletions can no longer be undone.
        self._undo.clear()
        self._trash.close()
        super().closeEvent(event)

    def _save_profile_state(self) -> None:
        """Store the directory, toolbar state and destination in the profile."""
        if self._files.current_dir:
            _cfg.set_last_dir(self._files.current_dir)
        if _cfg.get_restore_toolbar_state():
            _cfg.set_toolbar_state(self._collect_toolbar_state())
        self._schema.save_dest()

    def _collect_toolbar_state(self) -> dict:
        extension_mode, sidecar_mode = (
            self._pattern_values or self._toolbar_mode_values()
        )
        return {
            "mode": self._ui.cmbMode.currentIndex(),
            "recursive": self._ui.chkRecursive.isChecked(),
            "extension_mode": extension_mode,
            "sidecar_mode": sidecar_mode,
            "auto_preview": self._actions.auto_preview(),
            "filter": self._ui.edtFilter.text(),
        }

    def _restore_toolbar_state(self) -> None:
        """Restore the toolbar of the last session; its extension and
        sidecar modes are those of the Pattern tab."""
        state = _cfg.get_toolbar_state()
        if not state:
            return
        self._show_pattern_values()
        if "mode" in state:
            idx = int(state["mode"])
            if 0 <= idx < self._ui.cmbMode.count():
                self._ui.cmbMode.setCurrentIndex(idx)
        if "recursive" in state:
            self._ui.chkRecursive.setChecked(bool(state["recursive"]))
        ext_mode = resolve_extension_mode(state)
        if ext_mode is not None:
            idx = self._ui.cmbExtensionMode.findData(ext_mode)
            if idx >= 0:
                self._ui.cmbExtensionMode.setCurrentIndex(idx)
        if "sidecar_mode" in state:
            self._ui.chkSidecarMode.setChecked(bool(state["sidecar_mode"]))
        if "auto_preview" in state:
            self._actions.set_auto_preview(bool(state["auto_preview"]))
        if "filter" in state:
            self._ui.edtFilter.setText(str(state["filter"]))
        self._apply_mode_state()

    # ── Menu handlers ─────────────────────────────────────────────────────────

    def _on_quit(self) -> None:
        QApplication.quit()

    def _on_history(self) -> None:
        values = self._schema.fields()
        self._schema.save_dest()
        HistoryDialog(self._presets, self._window_state, self).exec()
        self._pattern.populate_pattern_combos()
        self._files.reload_filter_history()
        self._schema.reload_profile()
        self._schema.set_fields(values)

    def _on_settings(self) -> None:
        SettingsDialog(self._window_state, self).exec()
        self._file_actions.apply_icon_size()
        apply_button_icon_size(self)
        if self._ui.cmbExtensionMode.currentData() == "normalize":
            self._actions.request_auto_preview()

    def _on_sidecar_files(self) -> None:
        SidecarDialog(self._window_state, self).exec()
        # Categories drive the thumbnails, the sidecar column and grouping.
        self._files.apply_display()

    def _check_conversion_tables(self) -> None:
        """Warn when the conversion tables file of the profile is invalid."""
        loaded = _cfg.load_conversion_tables()
        if not loaded.problems:
            return
        QMessageBox.warning(
            self,
            _("Invalid conversion tables"),
            conversion.report(str(_cfg.conversion_tables_file()), loaded.problems),
        )

    def _on_conversion_tables(self) -> None:
        loaded = _cfg.load_conversion_tables()
        if loaded.problems:
            path = _cfg.conversion_tables_file()
            if loaded.readable:
                content = _(
                    "The editor shows what could be read from the file; what"
                    " it cannot show is dropped when saving."
                )
            else:
                content = _(
                    "Nothing could be read from the file: the editor opens"
                    " without any table."
                )
            message = "\n\n".join(
                [
                    conversion.report(str(path), loaded.problems),
                    content,
                    _("On saving, the current file is kept as {name}.").format(
                        name=path.name + ".bak"
                    ),
                    _("Open the editor anyway?"),
                ]
            )
            answer = QMessageBox.warning(
                self,
                _("Invalid conversion tables"),
                message,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        if ConversionDialog(self._window_state, self, loaded).exec():
            self._pattern.revalidate()
            self._actions.request_auto_preview()

    def _on_about(self) -> None:
        AboutDialog(self).exec()

    def _on_user_guide(self) -> None:
        QDesktopServices.openUrl(QUrl(i18n.user_guide_url()))

    def _on_keyboard_help(self) -> None:
        """Non-modal, kept between calls (geometry restored)."""
        if self._keyboard_help is None:
            self._keyboard_help = PatternHelpDialog(
                keyboard_html(),
                _("Keyboard and mouse shortcuts"),
                "keyboard_help",
                self._window_state,
                self,
            )
        self._keyboard_help.show()
        self._keyboard_help.raise_()
        self._keyboard_help.activateWindow()

    def _on_undo_stack(self) -> None:
        """Non-modal, kept between calls and updated as the stack changes."""
        if self._undo_stack_dialog is None:
            self._undo_stack_dialog = UndoStackDialog(
                self._undo, self._window_state, self
            )
        self._undo_stack_dialog.show()
        self._undo_stack_dialog.raise_()
        self._undo_stack_dialog.activateWindow()

    # ── Profiles ──────────────────────────────────────────────────────────────

    def _update_title(self) -> None:
        name = profiles.current()
        if name == profiles.DEFAULT:
            self.setWindowTitle("PBRenamer")
        else:
            self.setWindowTitle(f"PBRenamer [{name}]")

    def _build_profile_menu(self) -> None:
        menu = self._ui.menuProfile
        for action in self._profile_actions:
            menu.removeAction(action)
        self._profile_actions.clear()
        current = profiles.current()
        names = profiles.list_profiles()
        if current not in names:
            names = sorted([*names, current])
        for name in names:
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == current)
            action.setStatusTip(_("Switch to the profile “{name}”").format(name=name))
            action.triggered.connect(lambda _checked, n=name: self._switch_profile(n))
            self._profile_actions.append(action)

    def _ask_profile_name(self, title: str, label: str, text: str = "") -> str | None:
        name, ok = QInputDialog.getText(
            self, title, label, QLineEdit.EchoMode.Normal, text
        )
        name = name.strip()
        return name if ok and name else None

    def _on_profile_new(self) -> None:
        title = _("New profile")
        name = self._ask_profile_name(
            title,
            _("Profile name (letters, digits, “-” and “_”):"),
        )
        if name is None:
            return
        try:
            profiles.validate_new_name(name)
            profiles.create(name)
        except profiles.ProfileError as exc:
            QMessageBox.warning(self, title, str(exc))
            return
        self._switch_profile(name)

    def _on_profile_duplicate(self) -> None:
        title = _("Duplicate profile")
        source = profiles.current()
        name = self._ask_profile_name(
            title, _("New profile name (copy of “{source}”):").format(source=source)
        )
        if name is None:
            return
        self._save_profile_state()
        try:
            profiles.validate_new_name(name)
            profiles.duplicate(source, name)
        except profiles.ProfileError as exc:
            QMessageBox.warning(self, title, str(exc))
            return
        self._switch_profile(name)

    def _on_profile_rename(self) -> None:
        title = _("Rename profile")
        old = profiles.current()
        name = self._ask_profile_name(
            title,
            _(
                "New name of the profile “{name}” (letters, digits, “-” and “_”):"
            ).format(name=old),
            old,
        )
        if name is None or name == old:
            return
        self._save_profile_state()
        try:
            profiles.validate_new_name(name)
            profiles.rename(old, name)
        except profiles.ProfileError as exc:
            QMessageBox.warning(self, title, str(exc))
            return
        _log.info("Profile renamed: %s -> %s", old, name)
        # The presets point into the profile directory, which has moved.
        self._presets = PatternPresets()
        self._pattern.set_presets(self._presets)
        self._update_title()
        self.statusBar().showMessage(
            _("Profile “{old}” renamed to “{name}”.").format(old=old, name=name)
        )

    def _on_profile_delete(self) -> None:
        title = _("Delete profile")
        # Hidden profiles are never offered: they stay hidden.
        names = profiles.list_profiles()
        if len(names) < 2:
            QMessageBox.information(
                self,
                title,
                _(
                    "There is no profile to delete:"
                    " at least one visible profile must remain."
                ),
            )
            return
        current = profiles.current()
        index = names.index(current) if current in names else 0
        name, ok = QInputDialog.getItem(
            self, title, _("Profile to delete:"), names, index, False
        )
        if not ok:
            return
        question = _(
            "Delete the profile “{name}” and all its settings? This cannot be undone."
        ).format(name=name)
        if name == profiles.get_default():
            question += "\n\n" + _(
                "It is the default profile: at the next start you will be"
                " asked to choose a profile, and the command line will fail"
                " without --profile, until another default profile is set"
                " in the settings."
            )
        reply = QMessageBox.question(
            self,
            title,
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if name == current:
            self._switch_profile(profiles.fallback([n for n in names if n != name]))
        profiles.delete(name)
        self.statusBar().showMessage(_("Profile “{name}” deleted.").format(name=name))

    def _switch_profile(self, name: str) -> None:
        """Make *name* the current profile and load its settings.  The undo
        stack is kept: it only concerns files."""
        if name == profiles.current():
            return
        self._save_profile_state()
        self._files.forget_selections()
        profiles.use(name)
        _log.info("Profile: %s", name)

        self._presets = PatternPresets()
        self._pattern.set_presets(self._presets)
        self._schema.reload_profile()
        self._pattern.revalidate()
        self._ui.tabRules.blockSignals(True)
        self._ui.tabRules.setCurrentIndex(_TAB_OF_MODE[profiles.load()["mode"]])
        self._ui.tabRules.blockSignals(False)
        if _cfg.get_restore_toolbar_state():
            self._restore_toolbar_state()
        self._apply_mode_state()
        self._update_title()

        last_dir = _cfg.get_last_dir()
        if last_dir and os.path.isdir(last_dir) and last_dir != self._files.current_dir:
            self._files.current_dir = last_dir
            self._navigate_to(last_dir)
        self._files.clear_preview()
        self._file_actions.apply_profile()
        self._files.apply_display()
        # Loading the last folder of the profile remembered the one just left.
        self._files.forget_selections()
        self.statusBar().showMessage(_("Profile “{name}” loaded.").format(name=name))
        self._check_conversion_tables()

    def _on_profile_config(self) -> None:
        values = self._schema.fields()
        self._schema.save_dest()
        if (
            ProfileDialog(self._window_state, self).exec()
            != ProfileDialog.DialogCode.Accepted
        ):
            return
        self._schema.reload_profile()
        self._schema.set_fields(values)
        self._apply_mode_state()
        self._file_actions.apply_profile()
        self._files.apply_display()
        self._actions.request_auto_preview()

    def _on_template_accepted(self, fields: list[str]) -> None:
        """Template: fill the schema fields and switch to the Schema tab."""
        self._schema.set_fields(fields)
        self._ui.tabRules.setCurrentIndex(_SCHEMA_TAB)

    # ── Shortcuts menu ────────────────────────────────────────────────────────

    def _build_shortcuts_menu(self) -> None:
        menu = self._ui.menuShortcuts
        menu.clear()

        sys_bookmarks = system_bookmarks()
        for name, path in sys_bookmarks:
            action = menu.addAction(name)
            action.setStatusTip(path)
            action.triggered.connect(lambda _checked, p=path: self._on_shortcut(p))

        menu.addSeparator()

        prog_shortcuts = _cfg.get_shortcuts()
        for name, path in prog_shortcuts:
            action = menu.addAction(name)
            action.setStatusTip(path)
            action.triggered.connect(lambda _checked, p=path: self._on_shortcut(p))

        menu.addSeparator()
        menu.addAction(self._ui.actionEditShortcuts)

    def _on_shortcut(self, path: str) -> None:
        if not os.path.isdir(path):
            return
        self._files.current_dir = path
        self._navigate_to(path)
        self._files.reload()

    def _on_tree_context_menu(self, pos) -> None:
        index = self._ui.treeDirectory.indexAt(pos)
        path = (
            self._fs_model.filePath(index)
            if index.isValid()
            else self._files.current_dir
        )
        if not path or not os.path.isdir(path):
            return

        menu = QMenu(self)
        # The shortcut is only shown (after a tab): the window action holds it.
        key = QKeySequence(OPEN_FOLDER_KEYS[0]).toString(
            QKeySequence.SequenceFormat.NativeText
        )
        open_action = menu.addAction(
            QIcon(_resource("open.svg")), _("Open") + "\t" + key
        )
        open_action.setStatusTip(_("Open the folder in the file manager"))
        create_action = menu.addAction(QIcon(_resource("add.svg")), _("Create folder…"))
        create_action.setStatusTip(_("Create a new folder in this folder"))
        menu.addSeparator()
        add_action = menu.addAction(_("Add as shortcut…"))
        add_action.setStatusTip(path)
        chosen = menu.exec(self._ui.treeDirectory.viewport().mapToGlobal(pos))
        if chosen is open_action:
            _open_folder(path)
        elif chosen is create_action:
            self._create_folder(path)
        elif chosen is add_action:
            self._add_shortcut(path)

    def _create_folder(self, parent: str) -> None:
        """Ask for a name and create that folder in *parent*."""
        name, ok = QInputDialog.getText(
            self,
            _("Create folder"),
            _("Name of the new folder in {path}:").format(path=parent),
        )
        name = name.strip()
        if not ok or not name:
            return
        if name in (".", "..") or "/" in name or os.sep in name:
            message = _("Invalid folder name: “{name}”.").format(name=name)
        else:
            try:
                os.mkdir(os.path.join(parent, name))
            except FileExistsError:
                message = _("“{name}” already exists.").format(name=name)
            except OSError as exc:
                message = str(exc)
            else:
                _log.info("Created folder %s", os.path.join(parent, name))
                self._ui.treeDirectory.expand(self._fs_model.index(parent))
                self.statusBar().showMessage(
                    _("Folder “{name}” created.").format(name=name)
                )
                return
        QMessageBox.warning(
            self, _("Create folder"), message, QMessageBox.StandardButton.Ok
        )

    def _add_shortcut(self, path: str) -> None:
        """Ask for a name, proposing the folder name, and add the shortcut."""
        shortcuts = _cfg.get_shortcuts()
        if any(p == path for _, p in shortcuts):
            return
        name = ask_shortcut_name(self, path, os.path.basename(path) or path)
        if name is None:
            return
        shortcuts.append((name, path))
        _cfg.set_shortcuts(shortcuts)

    def _on_edit_shortcuts(self) -> None:
        ShortcutsDialog(self._window_state, self).exec()
