"""Actions on the listed files: the File menu, the Images menu, the file list
context menu, and the image viewer.

Any file: Open, Open with, Open or create sidecar, Template, Redate, Delete,
Orphan sidecars, Refresh.  Images and videos only: View (image viewer),
lossless rotations and EXIF orientation (undoable).  The actions apply to the
selected files, or to the current row when nothing is selected (Redate: to
every listed file).
"""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QDialog, QMessageBox

import pbrenamer.settings as _cfg
from pbrenamer import profiles
from pbrenamer.core import filetools, image_meta, image_ops, redate, schema, sidecar
from pbrenamer.core.capture_date import DateSource
from pbrenamer.core.trash import CrossDeviceError, SessionTrash
from pbrenamer.core.undo import (
    DeleteEntry,
    ExifResetEntry,
    RedateEntry,
    RotationEntry,
    UndoManager,
)
from pbrenamer.platform import open_with as _open_with
from pbrenamer.platform import trash as system_trash
from pbrenamer.ui.file_list import FileListController, _open_path
from pbrenamer.ui.image_viewer import ImageViewer
from pbrenamer.ui.list_follower import ListFollower
from pbrenamer.ui.orphan_sidecars_dialog import OrphanSidecarsDialog
from pbrenamer.ui.progress import FileProgress
from pbrenamer.ui.redate_dialog import RedateDialog
from pbrenamer.ui.rule_panel_schema import field_title
from pbrenamer.ui.schema_proposal_dialog import SchemaProposalDialog

_log = logging.getLogger(__name__)

# Above this many images, EXIF orientations are not read to enable the
# "Apply / Force EXIF orientation" actions: they stay enabled.
_EXIF_CHECK_MAX = 50


def _exec_dialog(dialog: QDialog) -> int:  # pragma: no cover — modal, patched in tests
    return dialog.exec()


def _ask(parent, title: str, text: str) -> bool:  # pragma: no cover — modal
    reply = QMessageBox.question(
        parent,
        title,
        text,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes,
    )
    return reply == QMessageBox.StandardButton.Yes


def _warn(parent, title: str, text: str, details: str = "") -> None:  # pragma: no cover
    box = QMessageBox(QMessageBox.Icon.Warning, title, text, parent=parent)
    if details:
        box.setDetailedText(details)
    box.exec()


def _ext(path: str) -> str:
    return os.path.splitext(path)[1][1:].lower()


class FileActions(QObject):
    """Wire the file and image actions of *ui* to the file list *files*."""

    undo_stack_changed = Signal()
    template_accepted = Signal(list)
    status_message = Signal(str)
    # The folder shown was removed because a deletion left it empty.
    current_dir_removed = Signal()

    def __init__(
        self,
        ui,
        files: FileListController,
        undo: UndoManager,
        window_state,
        parent,
        trash: SessionTrash | None = None,
    ) -> None:
        super().__init__(parent)
        self._trash = trash or SessionTrash(_cfg.cache_home() / "trash")
        self._ui = ui
        self._files = files
        self._undo = undo
        self._window_state = window_state
        self._window = parent
        self._viewer: ImageViewer | None = None
        self._read_schema_enabled()

        ui.actionFileOpen.triggered.connect(self.open_selected)
        ui.actionFileOpenWith.triggered.connect(self.open_with_selected)
        ui.actionFileOpenWithLast.triggered.connect(self.open_with_last_selected)
        ui.actionImageView.triggered.connect(self.view_selected)
        ui.actionFileTemplate.triggered.connect(self.template_selected)
        ui.actionFileRedate.triggered.connect(self.redate_selected)
        ui.actionFileDelete.triggered.connect(self.delete_selected)
        ui.actionFileOrphans.triggered.connect(self.show_orphans)
        ui.actionRotateLeft.triggered.connect(lambda: self.rotate_selected(-90))
        ui.actionRotate180.triggered.connect(lambda: self.rotate_selected(180))
        ui.actionRotateRight.triggered.connect(lambda: self.rotate_selected(90))
        ui.actionRotateExif.triggered.connect(lambda: self.rotate_selected("auto"))
        ui.actionResetExif.triggered.connect(self.reset_exif_selected)
        ui.actionRefresh.triggered.connect(self.refresh)
        # Menus holding Orphan sidecars and Open sidecar.
        for menu in (ui.menuFile, ui.menuContext):
            menu.aboutToShow.connect(self._update_orphans_action)
            menu.aboutToShow.connect(self._fill_open_sidecar_menu)
            menu.aboutToShow.connect(self._update_open_with_last)
            menu.aboutToHide.connect(self._reset_open_with_last)
        files.selection_changed.connect(self.update_enabled)
        files.files_reloaded.connect(self._on_files_reloaded)
        self._viewer_follower = ListFollower(
            files,
            lambda: self._viewer,
            on_selection=lambda: self._sync_viewer(),
            on_directory=lambda: self._sync_viewer(first_listed=True),
            on_reload=lambda: self._redisplay_viewer(),
        )
        files.view_requested.connect(self.show_in_viewer)

    def _read_schema_enabled(self) -> None:
        """Template only makes sense when the profile allows the Schema mode."""
        self._schema_enabled = profiles.mode_enabled(profiles.load(), "schema")

    # ── Targets ───────────────────────────────────────────────────────────────

    def targets(self) -> list[str]:
        """Selected files (a sidecar group counts as its base file), or the
        current row when nothing is selected."""
        paths = self._files.selected_bases()
        if not paths:
            item = self._ui.tblFiles.currentItem()
            if item is not None:
                paths = [item.data(0, Qt.ItemDataRole.UserRole)]
        return [p for p in paths if p and os.path.isfile(p)]

    @staticmethod
    def _extensions(category: str) -> frozenset[str]:
        return _cfg.get_sidecar_config().base_extensions.get(category, frozenset())

    def _images(self, paths: list[str]) -> list[str]:
        exts = self._extensions("image")
        return [p for p in paths if _ext(p) in exts]

    def _media(self, paths: list[str]) -> list[str]:
        exts = self._extensions("image") | self._extensions("video")
        return [p for p in paths if _ext(p) in exts]

    def _rotatable(self, images: list[str]) -> list[str]:
        if not image_ops.pillow_available():
            return []
        if image_ops.jpegtran_available():
            return images
        return [p for p in images if not image_ops.is_jpeg(p)]

    def update_enabled(self) -> None:
        """Enable the actions according to the targets."""
        ui = self._ui
        paths = self.targets()
        for act in (
            ui.actionFileOpen,
            ui.actionFileOpenWith,
            ui.actionFileOpenWithLast,
            ui.actionFileDelete,
        ):
            act.setEnabled(bool(paths))
        ui.actionImageView.setEnabled(bool(self._media(paths)))
        ui.actionFileTemplate.setEnabled(self._schema_enabled and len(paths) == 1)
        ui.actionFileRedate.setEnabled(self._can_redate())
        rotatable = self._rotatable(self._images(paths))
        for act in (ui.actionRotateLeft, ui.actionRotate180, ui.actionRotateRight):
            act.setEnabled(bool(rotatable))
        if len(rotatable) > _EXIF_CHECK_MAX:
            has_exif = True
        else:
            has_exif = any(image_ops.get_exif_orientation(p) for p in rotatable)
        ui.actionRotateExif.setEnabled(has_exif)
        ui.actionResetExif.setEnabled(has_exif and image_ops.pyexiv2_available())

    def _update_orphans_action(self) -> None:
        self._ui.actionFileOrphans.setEnabled(bool(self._files.orphan_sidecars()))

    def _on_files_reloaded(self) -> None:
        self.update_enabled()
        # Kept up to date for the File toolbar, not only when a menu opens.
        self._update_orphans_action()

    def _redisplay_viewer(self) -> None:
        """Same folder listed again: show the file of the viewer anew (its
        pixels may have changed, e.g. after a rotation)."""
        current = self._viewer.current_path
        if current is not None and os.path.isfile(current):
            self._viewer.refresh_paths({current})

    # ── Open, Open with ───────────────────────────────────────────────────────

    def open_selected(self) -> None:
        for path in self.targets():
            _open_path(path)

    def open_with_selected(self) -> None:
        for path in self.targets():
            _open_with.open_with(path, self._window)

    def open_with_last_selected(self) -> None:
        """Open each targeted file with the application last chosen for its
        type; for a file without one, ask for the application (Open with…)."""
        for path in self.targets():
            if not _open_with.open_with_last(path):
                _open_with.open_with(path, self._window)

    def _update_open_with_last(self) -> None:
        """Name the application last chosen for the first targeted file;
        disabled when there is none.  Checked when a menu is shown only:
        finding the type of a file may run a program."""
        paths = self.targets()
        app = _open_with.last_app(paths[0]) if paths else None
        action = self._ui.actionFileOpenWithLast
        action.setEnabled(app is not None)
        if app is None:
            action.setText(_("Open with the last application"))
        else:
            # "&" would mark a mnemonic in a menu.
            action.setText(_("Open with {app}").format(app=app.replace("&", "&&")))

    def _reset_open_with_last(self) -> None:
        """Once the menu is closed, keep the shortcut usable on any target
        (without a last application it falls back to Open with…)."""
        self._ui.actionFileOpenWithLast.setEnabled(bool(self.targets()))

    def sidecars_by_suffix(self) -> dict[str, list[str]]:
        """Sidecars the targeted files can have, existing or not, grouped by
        suffix (``xmp``, ``info.json``…): every suffix of the category of
        each file, whatever the sidecar mode; nothing for a file that is
        itself a sidecar.  Suffixes and paths sorted."""
        config = _cfg.get_sidecar_config()
        found: dict[str, list[str]] = {}
        for base in self.targets():
            for suffix in sidecar.suffixes_for(os.path.basename(base), config):
                path = sidecar.sidecar_path(base, suffix)
                found.setdefault(suffix.lower(), []).append(path)
        return {s: sorted(found[s]) for s in sorted(found)}

    def _fill_open_sidecar_menu(self) -> None:
        """One "Open or create sidecar" entry per suffix; disabled when the
        targeted files have no sidecar suffix or are sidecars themselves."""
        menu = self._ui.menuOpenSidecar
        menu.clear()
        by_suffix = self.sidecars_by_suffix()
        for suffix, paths in by_suffix.items():
            if len(paths) > 1:
                label = f"{suffix} ({len(paths)})"
            elif os.path.isfile(paths[0]):
                label = suffix
            else:
                label = _("{suffix} (new)").format(suffix=suffix)
            action = menu.addAction(label)
            action.setStatusTip(", ".join(os.path.basename(p) for p in paths))
            action.triggered.connect(
                lambda _checked=False, p=paths: self.open_sidecars(p)
            )
        menu.menuAction().setEnabled(bool(by_suffix))

    def open_sidecars(self, paths: list[str]) -> None:
        """Open the sidecars *paths*, creating the missing ones empty."""
        self._files.open_or_create_sidecars(paths)

    # ── Viewer ────────────────────────────────────────────────────────────────

    def view_selected(self) -> None:
        media = self._media(self.targets())
        if media:
            self.show_in_viewer(media[0])

    def show_in_viewer(self, path: str) -> None:
        """Open (or reuse) the viewer on *path*; with several media files
        selected, it browses them with its selection strip."""
        media = self._media(self._files.selected_bases())
        if self._viewer is None:
            self._viewer = self._create_viewer()
        elif not self._viewer.isVisible():
            # Reopened: the deletion confirmation starts again from the
            # profile, whatever the toolbar button was set to last time.
            self._viewer.set_confirm_deletions(
                profiles.load()["files"]["confirm_deletions"]
            )
        if path in media and len(media) > 1:
            self._viewer.set_selection(media, current=path)
        else:
            self._viewer.set_selection([path])
        self._viewer.show()
        self._viewer.raise_()
        self._viewer.activateWindow()

    def _sync_viewer(self, first_listed: bool = False) -> None:
        """Selection changed (the viewer is shown): it browses the
        selected media files.  It shows the current row when selected (the
        file just added), else keeps its file if still selected, else the
        first one.  An empty or media-less selection leaves it unchanged,
        except with *first_listed* (a folder just opened): the viewer then
        shows the first media file listed."""
        viewer = self._viewer
        media = self._media(self._files.selected_bases())
        if first_listed and not media:
            media = self._media(self._files.listed_bases())[:1]
        if not media:
            return
        item = self._ui.tblFiles.currentItem()
        row = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        row = self._files.base_of(row) if row else None
        if row in media:
            current = row
        elif viewer.current_path in media:
            current = viewer.current_path
        else:
            current = media[0]
        if media == viewer.selection_paths and current == viewer.current_path:
            return
        viewer.set_selection(media, current=current)

    def _create_viewer(self) -> ImageViewer:
        options = profiles.load()["viewer"]
        viewer = ImageViewer(
            self._window_state,
            self._window,
            zoom_step_percent=options["zoom_step_percent"],
            zoom_max_percent=options["zoom_max_percent"],
            auto_rotate=options["exif_auto_rotate"],
            metadata_panel_side=options["metadata_panel_side"],
            video_extensions=self._extensions("video"),
            sidecars_of=lambda p: self._files.sidecars_map([p])[p],
            confirm_deletions=profiles.load()["files"]["confirm_deletions"],
            template_enabled=self._schema_enabled,
        )
        viewer.navigate_prev.connect(lambda: self._navigate_viewer(-1))
        viewer.navigate_next.connect(lambda: self._navigate_viewer(+1))
        viewer.open_requested.connect(lambda: self._on_viewer(_open_path))
        viewer.open_with_requested.connect(
            lambda: self._on_viewer(lambda p: _open_with.open_with(p, viewer))
        )
        viewer.open_with_last_requested.connect(
            lambda: self._on_viewer(
                lambda p: (
                    _open_with.open_with_last(p) or _open_with.open_with(p, viewer)
                )
            )
        )
        viewer.template_requested.connect(lambda: self._on_viewer(self.template))
        viewer.deselect_requested.connect(lambda p: self._files.deselect_paths([p]))
        viewer.delete_requested.connect(self._delete_from_viewer)
        viewer.rotate_requested.connect(self._rotate_from_viewer)
        viewer.field_requested.connect(self._files.field_requested)
        return viewer

    def apply_icon_size(self) -> None:
        """Settings changed: the viewer resizes its toolbar icons."""
        if self._viewer is not None:
            self._viewer.apply_icon_size()

    def apply_profile(self) -> None:
        """Profile changed: the viewer is rebuilt with its settings."""
        self._read_schema_enabled()
        self.update_enabled()
        if self._viewer is not None:
            self._viewer.close()
            self._viewer.deleteLater()
            self._viewer = None

    def _on_viewer(self, action) -> None:
        path = self._viewer.current_path if self._viewer is not None else None
        if path is not None:
            action(path)

    def _rotate_from_viewer(self, op) -> None:
        path = self._viewer.current_path if self._viewer is not None else None
        if path is None:
            return
        if op == "reset_exif":
            self.reset_exif([path])
        else:
            self.rotate([path], op)

    def _navigate_viewer(self, direction: int) -> None:
        """Arrow keys in the viewer showing a single file: select the
        previous/next media file of the list (wrapping around in circular
        mode); the viewer follows the selection."""
        if self._viewer is None or self._viewer.current_path is None:
            return
        listed = self._files.listed_paths()
        media = set(self._media(listed))
        try:
            start = listed.index(self._viewer.current_path)
        except ValueError:
            return
        count = len(listed)
        for step in range(1, count):
            row = start + step * direction
            if self._viewer.circular_navigation:
                row %= count
            elif not 0 <= row < count:
                return
            if listed[row] in media:
                self._files.select_paths([listed[row]])
                self._ui.tblFiles.scrollToItem(self._ui.tblFiles.currentItem())
                return

    # ── Template ──────────────────────────────────────────────────────────────

    def template_selected(self) -> None:
        paths = self.targets()
        if len(paths) == 1:
            self.template(paths[0])

    def template(self, path: str) -> None:
        """Infer the schema fields from *path*; on confirmation, emit them."""
        settings = profiles.get_schema()
        count = settings["field_count"]
        proposed = schema.infer_fields(path, count, profiles.get_all_history())
        if proposed is None:
            QMessageBox.information(
                self._window,
                _("Template"),
                _(
                    "Could not determine a template for “{name}”.\n"
                    "No part of the file name matches any field history."
                ).format(name=os.path.basename(path)),
            )
            return
        titles = [field_title(settings["field_titles"], i) for i in range(count)]
        dialog = SchemaProposalDialog(titles, proposed, self._window)
        if _exec_dialog(dialog) == QDialog.DialogCode.Accepted:
            self.template_accepted.emit(proposed)

    # ── Redate ────────────────────────────────────────────────────────────────

    def redate_targets(self) -> list[str]:
        """Selected files, or every listed file when nothing is selected, in
        list order (in sidecar mode, sidecars follow their main file)."""
        paths = self._files.selected_paths() or self._files.listed_paths()
        return [p for p in paths if p and os.path.isfile(p)]

    def _can_redate(self) -> bool:
        """True with at least 1 redate target.  Called at each selection
        change: stops at the first file, the others are not looked at."""
        items = self._ui.tblFiles.selectedItems() or self._files.all_items()
        paths = (item.data(0, Qt.ItemDataRole.UserRole) for item in items)
        return any(p and os.path.isfile(p) for p in paths)

    def _capture_dates(
        self, paths: list[str]
    ) -> dict[DateSource, list[int | None]] | None:
        """Capture dates of *paths* (see redate.metadata_dates()), with a
        progress window; None when cancelled."""
        bases = list(dict.fromkeys(self._files.base_of(p) for p in paths))
        sidecars = self._files.sidecars_map(bases)
        label = _("Reading the dates of the images…")
        with FileProgress(self._window, label, len(bases)) as progress:
            return redate.metadata_dates(
                paths, self._files.base_of, sidecars, progress.step
            )

    def redate_selected(self) -> None:
        """Ask for the dates, then set them (undoable); report the failures."""
        title = _("Redate")
        paths = self.redate_targets()
        if not paths:
            return
        spaced_problem = ""
        if self._ui.chkRecursive.isChecked():
            spaced_problem = _(
                "Only within a single folder: uncheck “Recursive” to use it."
            )
        # The dates of the sidecars would widen the range for no reason.
        mains = [p for p in paths if self._files.base_of(p) == p]
        limits = redate.mtimes(mains) or redate.mtimes(paths)
        if limits is None:
            _warn(self._window, title, _("The dates of the files cannot be read."))
            return
        metadata = self._capture_dates(paths)
        if metadata is None:
            return
        dialog = RedateDialog(
            len(paths),
            *limits,
            self._window_state,
            self._window,
            metadata=metadata,
            spaced_problem=spaced_problem,
        )
        accepted = _exec_dialog(dialog) == QDialog.DialogCode.Accepted
        dates = dialog.dates() if accepted else []
        dialog.deleteLater()
        if not accepted:
            return
        done, errors = redate.apply_dates(paths, dates)
        if done:
            self._undo.add(RedateEntry(done))
            self.undo_stack_changed.emit()
            self._files.reload()
            # After the reload, which shows its own message.
            self.status_message.emit(_("{n} file(s) redated.").format(n=len(done)))
        if errors:
            _warn(
                self._window,
                title,
                _("{n} file(s) could not be redated.").format(n=len(errors)),
                "\n".join(errors),
            )

    # ── Refresh ───────────────────────────────────────────────────────────────

    def refresh(self) -> None:
        """List the folder again, the image metadata read anew: a file
        changed by another program may have kept its dates and size."""
        image_meta.clear_cache()
        self._files.reload()

    # ── Delete ────────────────────────────────────────────────────────────────

    def delete_selected(self) -> None:
        self.delete(self.targets(), self._window)

    def delete(
        self, paths: list[str], parent=None, *, confirm: bool | None = None
    ) -> list[str]:
        """Delete *paths*, with their sidecars in sidecar mode; return the
        deleted files.  *confirm*, when given, overrides the profile's
        deletion confirmation.

        When nothing stays selected, the next file of the list is selected
        (the previous one after the last row), and the viewer follows."""
        if not paths:
            return []
        files = self._with_sidecars(paths)
        return self._delete_and_select(
            files,
            parent or self._window,
            self._files.next_path_after(files),
            confirm=confirm,
        )

    def _with_sidecars(self, paths: list[str]) -> list[str]:
        """*paths* followed by their sidecars in sidecar mode; outside it,
        sidecars are independent files and *paths* alone are returned."""
        if not self._files.sidecar_mode_active():
            return list(dict.fromkeys(paths))
        sidecars = self._files.sidecars_map(paths)
        return list(dict.fromkeys(f for p in paths for f in [p, *sidecars[p]]))

    def _delete_and_select(
        self,
        files: list[str],
        parent,
        next_path: str | None,
        *,
        confirm: bool | None = None,
    ) -> list[str]:
        """Delete *files*, then select *next_path* unless part of the
        selection remains.  A viewer left on a deleted file (the selected
        file is no media) moves to the nearest media file, or closes."""
        viewer = self._viewer
        if viewer is not None and not viewer.isVisible():
            viewer = None
        shown = viewer.current_path if viewer is not None else None
        fallback = self._neighbour_media(shown, set(files)) if shown in files else None
        deleted = self.delete_files(files, parent, confirm=confirm)
        if not deleted:
            return deleted
        self._files.reload()
        if self._files.selected_paths():
            self._files.set_current_path(next_path)
        elif next_path is not None:
            self._files.select_paths([next_path])
        if viewer is not None and viewer.current_path in deleted:
            if fallback is None:
                viewer.close()
            else:
                viewer.set_selection([fallback])
        return deleted

    def _neighbour_media(self, path: str, gone: set[str]) -> str | None:
        """The media file of the list following *path*, else the one
        preceding it, ignoring the files of *gone*."""
        listed = self._files.listed_paths()
        if path not in listed:
            return None
        row = listed.index(path)
        media = set(self._media(listed)) - gone
        after = [p for p in listed[row + 1 :] if p in media]
        if after:
            return after[0]
        before = [p for p in listed[:row] if p in media]
        return before[-1] if before else None

    def _delete_from_viewer(self) -> None:
        """Delete the file shown by the viewer.  Browsing a multiple
        selection, it then shows the next file of the selection; after the
        last one, the first in circular mode, else the new last one.
        Showing a single file, the next media file of the list is selected
        (the previous one after the last), and the viewer shows it; without
        any media file left, the next file is selected and the viewer closes.

        The viewer is then activated again: the confirmation box leaves no
        active window behind, and its keyboard shortcuts need one."""
        viewer = self._viewer
        path = viewer.current_path if viewer is not None else None
        if path is None:
            return
        self._delete_viewer_file(viewer, path)
        if viewer.isVisible():
            viewer.raise_()
            viewer.activateWindow()

    def _delete_viewer_file(self, viewer: ImageViewer, path: str) -> None:
        selection = viewer.selection_paths
        confirm = viewer.confirm_deletions
        if len(selection) < 2 or path not in selection:
            files = self._with_sidecars([path])
            target = self._neighbour_media(path, set(files))
            if target is None:
                target = self._files.next_path_after(files)
            self._delete_and_select(files, viewer, target, confirm=confirm)
            return
        index = selection.index(path)
        deleted = set(self.delete([path], viewer, confirm=confirm))
        remaining = [p for p in selection if p not in deleted]
        if path not in deleted or not remaining:
            return
        if index < len(remaining):
            current = remaining[index]
        elif viewer.circular_navigation:
            current = remaining[0]
        else:
            current = remaining[-1]
        viewer.set_selection(remaining, current=current)
        self._files.set_current_path(current)

    def delete_files(
        self, files: list[str], parent, *, confirm: bool | None = None
    ) -> list[str]:
        """Confirm (per profile, unless *confirm* is given), then delete
        *files* as the profile's deletion mode says; return the deleted ones.
        Permanently deleting the files a trash cannot take is always asked.

        Files moved to a trash (system or session) form one undoable batch.
        Errors are reported together."""
        options = profiles.load()["files"]
        mode = options["deletion_mode"]
        if confirm is None:
            confirm = options["confirm_deletions"]
        if confirm and not _ask(
            parent, _("Confirm deletion"), self._confirm_text(files, options)
        ):
            return []
        done: set[str] = set()
        trashed: list[tuple[str, str]] = []
        foreign: list[str] = []
        errors: list[str] = []
        for path in files:
            name = os.path.basename(path)
            if mode == "system":
                where = system_trash.move_to_trash(path)
                if where is None:
                    message = _("Could not move to trash: {name}")
                    errors.append(message.format(name=name))
                else:
                    trashed.append((os.path.abspath(path), where))
                    done.add(path)
                continue
            if mode == "session":
                try:
                    trashed.append((os.path.abspath(path), self._trash.put(path)))
                    done.add(path)
                except CrossDeviceError:
                    foreign.append(path)
                except OSError as exc:
                    errors.append(f"{name}: {exc}")
                continue
            self._remove_file(path, done, errors)
        if foreign and _ask(
            parent, _("Confirm deletion"), self._foreign_text(foreign, options)
        ):
            for path in foreign:
                self._remove_file(path, done, errors)
        deleted = [path for path in files if path in done]
        _log.info("Deleted %d file(s), mode=%s", len(deleted), mode)
        if trashed:
            self._undo.add(DeleteEntry(trashed, system=mode == "system"))
            self.undo_stack_changed.emit()
        if options["prune_dirs_on_delete"]:
            filetools.prune_empty_dirs(deleted, ancestors=options["prune_parent_dirs"])
            shown = self._files.current_dir
            if shown and not os.path.isdir(shown):
                self.current_dir_removed.emit()
        if errors:
            _warn(parent, _("Deletion error"), "\n".join(errors))
        return deleted

    @staticmethod
    def _remove_file(path: str, done: set[str], errors: list[str]) -> None:
        try:
            os.remove(path)
            done.add(path)
        except OSError as exc:
            errors.append(f"{os.path.basename(path)}: {exc}")

    @staticmethod
    def _foreign_text(files: list[str], options: dict) -> str:
        if len(files) > options["delete_list_max_files"]:
            text = _(
                "{count} files are on another file system than the session "
                "trash and cannot be moved to it.\n"
                "Delete them permanently? This cannot be undone."
            )
            return text.format(count=len(files))
        names = "\n".join(os.path.basename(f) for f in files)
        text = _(
            "These files are on another file system than the session trash "
            "and cannot be moved to it:\n{names}\n"
            "Delete them permanently? This cannot be undone."
        )
        return text.format(names=names)

    @staticmethod
    def _confirm_text(files: list[str], options: dict) -> str:
        many = len(files) > options["delete_list_max_files"]
        names = "\n".join(os.path.basename(f) for f in files)
        mode = options["deletion_mode"]
        if mode == "system":
            if many:
                return _("Move {count} files to trash?").format(count=len(files))
            return _("Move to trash:\n{names}").format(names=names)
        if mode == "session":
            if many:
                text = _("Move {count} files to the session trash?")
                return text.format(count=len(files))
            return _("Move to the session trash:\n{names}").format(names=names)
        if many:
            return _("Permanently delete {count} files?").format(count=len(files))
        return _("Permanently delete:\n{names}").format(names=names)

    # ── Orphan sidecars ───────────────────────────────────────────────────────

    def show_orphans(self) -> None:
        dialog = OrphanSidecarsDialog(
            self._files.orphan_sidecars(),
            lambda files: self.delete_files(files, dialog),
            self._window_state,
            self._window,
        )
        _exec_dialog(dialog)
        self._files.reload()

    # ── Rotations and EXIF orientation ────────────────────────────────────────

    def rotate_selected(self, op: image_ops.Op) -> None:
        self.rotate(self._rotatable(self._images(self.targets())), op)

    def rotate(self, paths: list[str], op: image_ops.Op) -> None:
        """Rotate *paths* without loss (undoable); report the failures."""
        done: list[tuple[str, image_ops.Op, int | None]] = []
        errors: list[str] = []
        label = _("Rotating images…")
        with FileProgress(self._window, label, len(paths)) as progress:
            for path in paths:
                if not progress.step():
                    break
                orientation = image_ops.get_exif_orientation(path)
                if op == "auto" and orientation is None:
                    continue
                try:
                    inverse = image_ops.rotate_lossless(path, op)
                except (OSError, RuntimeError, ValueError) as exc:
                    errors.append(f"{os.path.basename(path)}\n{exc}")
                    continue
                done.append((path, inverse, orientation))
        if errors:
            _warn(
                self._window,
                _("Rotation unavailable"),
                _("{n} file(s) could not be rotated.").format(n=len(errors)),
                "\n\n".join(errors),
            )
        if done:
            self._undo.add(RotationEntry(done))
            self.undo_stack_changed.emit()
            self.status_message.emit(_("{n} file(s) rotated.").format(n=len(done)))
            self._files.reload()

    def reset_exif_selected(self) -> None:
        self.reset_exif(self._images(self.targets()))

    def reset_exif(self, paths: list[str]) -> None:
        """Set the EXIF orientation of *paths* to 1 (undoable)."""
        done: list[tuple[str, int]] = []
        label = _("Resetting EXIF orientations…")
        with FileProgress(self._window, label, len(paths)) as progress:
            for path in paths:
                if not progress.step():
                    break
                orientation = image_ops.get_exif_orientation(path)
                if orientation is None:
                    continue
                image_ops.set_exif_orientation(path, 1)
                done.append((path, orientation))
        if done:
            self._undo.add(ExifResetEntry(done))
            self.undo_stack_changed.emit()
            self.status_message.emit(
                _("{n} EXIF orientation tag(s) reset.").format(n=len(done))
            )
            self._files.reload()
