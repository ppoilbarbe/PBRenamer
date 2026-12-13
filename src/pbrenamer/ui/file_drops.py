"""Files moved or copied by drag and drop onto the folder tree or the list."""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMainWindow, QMessageBox

import pbrenamer.settings as _cfg
from pbrenamer import profiles
from pbrenamer.core import filetools, sidecar
from pbrenamer.core.undo import CopyEntry, MoveEntry, UndoManager
from pbrenamer.platform.fs import same_file_path
from pbrenamer.ui.file_list import FileListController

_log = logging.getLogger(__name__)

# (source, destination) pairs of a file and the sidecars that follow it,
# moved or skipped as a whole.
_Unit = list[tuple[str, str]]


class FileDrops(QObject):
    """Move or copy the files dropped on the folder tree or the file list."""

    undo_stack_changed = Signal()
    # The folder shown was removed because a move left it empty.
    current_dir_removed = Signal()

    def __init__(
        self,
        ui,
        files: FileListController,
        undo: UndoManager,
        parent: QMainWindow,
    ) -> None:
        super().__init__(parent)
        self._ui = ui
        self._files = files
        self._undo = undo
        self._window = parent
        self._ui.treeDirectory.files_dropped.connect(self.drop_files)
        self._ui.tblFiles.files_dropped.connect(self.drop_files)
        self._ui.tblFiles.sidecars_of = self.dragged_sidecars_of

    def dragged_sidecars_of(self, path: str) -> list[str]:
        """Sidecars dragged along with *path*: only in sidecar mode, where a
        sidecar follows its base file; otherwise every file is independent."""
        if not self._files.sidecar_mode_active():
            return []
        return self._files.listed_sidecars(path) or []

    def _with_sidecars(self, paths: list[str]) -> list[list[str]]:
        """Group dropped *paths* with the sidecars that follow them: each
        unit is [path, *sidecars], moved or skipped as a whole.  Sidecars
        come from the listing, or from the disk for files dropped from
        another application.  Outside sidecar mode, each file is a unit of
        its own and no sidecar follows it."""
        paths = list(dict.fromkeys(paths))
        if not self._files.sidecar_mode_active():
            return [[p] for p in paths]
        listed = set(self._files.listed_paths())
        known = {
            p: self._files.listed_sidecars(p) if p in listed else None for p in paths
        }
        on_disk = sidecar.sidecars_on_disk(
            [p for p in paths if known[p] is None], _cfg.get_sidecar_config()
        )
        followers = {
            p: known[p] if known[p] is not None else on_disk.get(p, []) for p in paths
        }
        claimed = {sc for p in paths for sc in followers[p]}
        return [[p, *followers[p]] for p in paths if p not in claimed]

    def drop_files(self, paths: list[str], target_dir: str, move: bool) -> None:
        """Move (or copy) *paths* into *target_dir*, with their sidecars in
        sidecar mode, after asking what to do with the files already there."""
        if not paths or not os.path.isdir(target_dir):
            return
        units, errors = self._targets(paths, target_dir)
        if not units:
            self._report(errors, move)
            return
        chosen = self._resolve_collisions(units, target_dir)
        if chosen is None:
            return
        units, overwrite = chosen
        pending = [pair for unit in units for pair in unit]
        _log.info(
            "%s %d file(s) into %s",
            "Moving" if move else "Copying",
            len(pending),
            target_dir,
        )
        next_path = self._files.next_path_after([src for src, _dest in pending])
        any_success = self._transfer(pending, move, overwrite, errors)
        self._report(errors, move)
        if any_success:
            self._files.reload()
            if move and not self._files.selected_paths():
                self._files.set_current_path(next_path)

    def _targets(
        self, paths: list[str], target_dir: str
    ) -> tuple[list[_Unit], list[str]]:
        """The (source, destination) pairs of each unit, without the files
        already there or gone, and the errors of the folders dropped into
        themselves."""
        units: list[_Unit] = []
        errors: list[str] = []
        for unit in self._with_sidecars(paths):
            pairs: _Unit = []
            for src in unit:
                if not os.path.exists(src):
                    continue
                dest = os.path.join(target_dir, os.path.basename(src.rstrip(os.sep)))
                if same_file_path(dest, src, target_dir):
                    continue
                if os.path.isdir(src):
                    src_abs = os.path.abspath(src)
                    target_abs = os.path.abspath(target_dir)
                    if target_abs == src_abs or target_abs.startswith(src_abs + os.sep):
                        errors.append(
                            f"{os.path.basename(src)}: "
                            + _("cannot move/copy a folder into itself")
                        )
                        continue
                pairs.append((src, dest))
            if pairs:
                units.append(pairs)
        return units, errors

    def _resolve_collisions(
        self, units: list[_Unit], target_dir: str
    ) -> tuple[list[_Unit], bool] | None:
        """Ask what to do when destinations exist: the units to transfer and
        whether to overwrite, or None when cancelled."""
        conflicts = [(s, d) for unit in units for s, d in unit if os.path.exists(d)]
        if not conflicts:
            return units, False
        box = QMessageBox(self._window)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(_("Confirm overwrite"))
        msg = _("{n} item(s) already exist in {dir} and would be overwritten.")
        box.setText(msg.format(n=len(conflicts), dir=target_dir))
        overwrite_btn = box.addButton(_("Overwrite"), QMessageBox.ButtonRole.YesRole)
        skip_btn = box.addButton(_("Skip"), QMessageBox.ButtonRole.NoRole)
        cancel_btn = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(cancel_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is cancel_btn:
            return None
        if clicked is skip_btn:
            # A file and its sidecars are skipped together.
            conflict_set = set(conflicts)
            units = [u for u in units if not conflict_set.intersection(u)]
        return units, clicked is overwrite_btn

    def _transfer(
        self,
        pending: list[tuple[str, str]],
        move: bool,
        overwrite: bool,
        errors: list[str],
    ) -> bool:
        """Move or copy *pending*, recording the undo entry and adding the
        failures to *errors*; return True when any file was transferred."""
        done: list[tuple[str, str]] = []
        any_success = False
        for src, dest in pending:
            existed = os.path.lexists(dest)
            op = filetools.move_path if move else filetools.copy_path
            ok, err = op(src, dest, overwrite=overwrite)
            if ok:
                any_success = True
                # An overwritten copy cannot be undone by deleting it.
                if move or not existed:
                    done.append((src, dest))
            else:
                errors.append(f"{os.path.basename(src)}: {err}")
        if done:
            self._undo.add(MoveEntry(done) if move else CopyEntry(done))
            self.undo_stack_changed.emit()
        if move and done:
            self._prune_after_move([src for src, _dest in done])
        return any_success

    def _report(self, errors: list[str], move: bool) -> None:
        if errors:
            QMessageBox.warning(
                self._window,
                _("Move errors") if move else _("Copy errors"),
                "\n".join(errors),
                QMessageBox.StandardButton.Ok,
            )

    def _prune_after_move(self, sources: list[str]) -> None:
        """Remove the folders the move left empty, as the profile says; when
        the folder shown is one of them, tell the window."""
        options = profiles.load()["files"]
        if not options["prune_dirs_on_move"]:
            return
        filetools.prune_empty_dirs(sources, ancestors=options["prune_parent_dirs"])
        current = self._files.current_dir
        if current and not os.path.isdir(current):
            self.current_dir_removed.emit()
