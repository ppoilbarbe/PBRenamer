"""Windows that follow the file list: the image viewer, the file information
window.  One place connects them to the signals of the list."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QWidget


class ListFollower:
    """Keep a window in step with the file list *files*.

    *window* returns the window, or None while it does not exist; nothing is
    done while it is hidden.  The window is told:

    * *on_selection*: the selection changed;
    * *on_directory*: another folder was opened;
    * *on_reload*: the same folder was listed again, the files shown may have
      changed on disk (rotation, EXIF reset…).
    """

    def __init__(
        self,
        files,
        window: Callable[[], QWidget | None],
        *,
        on_selection: Callable[[], None],
        on_directory: Callable[[], None],
        on_reload: Callable[[], None],
    ) -> None:
        self._files = files
        self._window = window
        files.selection_changed.connect(lambda: self._call(on_selection))
        files.directory_loaded.connect(lambda: self._call(on_directory))
        files.files_reloaded.connect(self._on_files_reloaded)
        self._on_reload = on_reload

    def _call(self, handler: Callable[[], None]) -> None:
        window = self._window()
        if window is not None and window.isVisible():
            handler()

    def _on_files_reloaded(self) -> None:
        # Another folder: directory_loaded follows, on_directory handles it.
        if not self._files.directory_changed:
            self._call(self._on_reload)
