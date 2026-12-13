"""Directory tree: navigation, context menu, folder creation, Shortcuts menu."""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QDir, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileSystemModel,
    QInputDialog,
    QMainWindow,
    QMenu,
    QMessageBox,
)

import pbrenamer.settings as _cfg
from pbrenamer.platform import system_bookmarks
from pbrenamer.resources import path as _resource
from pbrenamer.ui.file_list import FileListController
from pbrenamer.ui.main_window_ui import OPEN_FOLDER_KEYS
from pbrenamer.ui.shortcuts_dialog import ShortcutsDialog, ask_shortcut_name
from pbrenamer.ui.window_state import WindowState

_log = logging.getLogger(__name__)


def nearest_existing_dir(path: str) -> str | None:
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


class DirectoryPanel(QObject):
    """Own the directory tree and the Shortcuts menu: the folder chosen in
    either is listed by the file list."""

    status_message = Signal(str)

    def __init__(
        self,
        ui,
        files: FileListController,
        window_state: WindowState,
        parent: QMainWindow,
    ) -> None:
        super().__init__(parent)
        self._ui = ui
        self._files = files
        self._window_state = window_state
        self._window = parent

        self._fs_model = QFileSystemModel(self)
        root_idx = self._fs_model.setRootPath(QDir.rootPath())
        self._fs_model.setFilter(QDir.Filter.AllDirs | QDir.Filter.NoDotAndDotDot)
        tree = self._ui.treeDirectory
        tree.setModel(self._fs_model)
        tree.setRootIndex(root_idx)
        for col in range(1, self._fs_model.columnCount()):
            tree.hideColumn(col)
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
        tree.pressed.connect(self._cancel_reveal)
        tree.verticalScrollBar().actionTriggered.connect(self._cancel_reveal)

        tree.selectionModel().selectionChanged.connect(
            lambda *_: self._on_directory_selected()
        )
        tree.customContextMenuRequested.connect(self._on_tree_context_menu)
        self._ui.actionOpenCurrentFolder.triggered.connect(self._on_open_current_folder)
        self._ui.actionEditShortcuts.triggered.connect(self._on_edit_shortcuts)
        self._ui.menuShortcuts.aboutToShow.connect(self._build_shortcuts_menu)

    # ── Navigation ────────────────────────────────────────────────────────────

    def navigate_to(self, path: str) -> None:
        """Make *path* the current folder of the tree, and keep it in view."""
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

    def show_dir(self, path: str) -> None:
        """Select *path* in the tree and list it, even when QFileSystemModel
        hasn't populated the index for *path* yet (deep paths are loaded
        lazily in background threads; index() returns invalid until each
        ancestor has been fetched, so selectionChanged never fires and the
        file list is never reloaded).  Fall back to a direct assignment."""
        self.navigate_to(path)
        if os.path.isdir(path) and self._files.current_dir != path:
            self._files.set_directory(path)

    def leave_removed_dir(self) -> None:
        """The folder shown no longer exists (removed because a deletion or a
        rename or a move left it empty): show its nearest existing parent."""
        current = self._files.current_dir
        if not current or os.path.isdir(current):
            return
        existing = nearest_existing_dir(current)
        if existing is None:
            return
        _log.info("Folder %s removed, showing %s", current, existing)
        self.show_dir(existing)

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

    def _on_open_current_folder(self) -> None:
        path = self._files.current_dir
        if path and os.path.isdir(path):
            _open_folder(path)

    # ── Context menu ──────────────────────────────────────────────────────────

    def _on_tree_context_menu(self, pos) -> None:
        index = self._ui.treeDirectory.indexAt(pos)
        path = (
            self._fs_model.filePath(index)
            if index.isValid()
            else self._files.current_dir
        )
        if not path or not os.path.isdir(path):
            return

        menu = QMenu(self._window)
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
            self._window,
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
                self.status_message.emit(
                    _("Folder “{name}” created.").format(name=name)
                )
                return
        QMessageBox.warning(
            self._window, _("Create folder"), message, QMessageBox.StandardButton.Ok
        )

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
        self.navigate_to(path)
        self._files.reload()

    def _add_shortcut(self, path: str) -> None:
        """Ask for a name, proposing the folder name, and add the shortcut."""
        shortcuts = _cfg.get_shortcuts()
        if any(p == path for _, p in shortcuts):
            return
        name = ask_shortcut_name(self._window, path, os.path.basename(path) or path)
        if name is None:
            return
        shortcuts.append((name, path))
        _cfg.set_shortcuts(shortcuts)

    def _on_edit_shortcuts(self) -> None:
        ShortcutsDialog(self._window_state, self._window).exec()
