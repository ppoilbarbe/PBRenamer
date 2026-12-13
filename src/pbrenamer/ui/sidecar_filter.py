"""Filter of the file list on the content of the sidecars, and its history."""

from __future__ import annotations

import logging
import re

from PySide6.QtCore import QObject, QTimer, Signal

import pbrenamer.settings as _cfg
from pbrenamer import profiles
from pbrenamer.core import sidecar

_log = logging.getLogger(__name__)

_FILTER_DEBOUNCE_MS = 400
_INVALID_FILTER_STYLE = "QLineEdit { border: 1px solid red; }"


class SidecarFilter(QObject):
    """Drive the sidecar filter field: a regular expression applied, after a
    short delay, to the content of the sidecars of each listed file."""

    # The pattern in force changed: the list must be read again.
    changed = Signal()

    def __init__(self, ui, parent: QObject) -> None:
        super().__init__(parent)
        self._ui = ui
        self._cache = sidecar.ContentCache()
        self._pattern: re.Pattern[str] | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_FILTER_DEBOUNCE_MS)
        self._timer.timeout.connect(self.apply_pattern)
        combo = self._ui.cmbSidecarFilter
        combo.editTextChanged.connect(self._on_edited)
        combo.lineEdit().returnPressed.connect(self._on_return)

    @property
    def active(self) -> bool:
        """True when a pattern filters the listing."""
        return self._pattern is not None

    @property
    def pending(self) -> bool:
        """True while a pattern being typed waits for the delay."""
        return self._timer.isActive()

    def apply(self, entries: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Keep the *entries* whose sidecars match the pattern in force."""
        if self._pattern is None:
            return entries
        groups = sidecar.build_sidecar_groups(entries, _cfg.get_sidecar_config())
        return sidecar.filter_by_content(entries, groups, self._pattern, self._cache)

    def _on_edited(self, text: str) -> None:
        line = self._ui.cmbSidecarFilter.lineEdit()
        try:
            sidecar.compile_content_filter(text)
        except re.error:
            line.setStyleSheet(_INVALID_FILTER_STYLE)
            self._timer.stop()
            return
        line.setStyleSheet("")
        self._timer.start()

    def apply_pattern(self) -> None:
        """Put the pattern of the field in force, unless invalid or the same
        as before."""
        text = self._ui.cmbSidecarFilter.currentText()
        try:
            regex = sidecar.compile_content_filter(text) if text else None
        except re.error:
            return
        old = self._pattern.pattern if self._pattern else None
        if (regex.pattern if regex else None) == old:
            return
        _log.info("Sidecar filter: %r", text)
        self._pattern = regex
        self.changed.emit()

    def _on_return(self) -> None:
        self._timer.stop()
        self.apply_pattern()
        text = self._ui.cmbSidecarFilter.currentText().strip()
        if not text or self._pattern is None:
            return
        history = [h for h in profiles.get_history("sidecar_filter") if h != text]
        history.insert(0, text)
        del history[profiles.load()["display"]["history_max"] :]
        profiles.set_history("sidecar_filter", history)
        self.reload_history()

    def reload_history(self) -> None:
        """Refill the sidecar filter list from the profile, keeping the text."""
        combo = self._ui.cmbSidecarFilter
        text = combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(profiles.get_history("sidecar_filter"))
        combo.setCurrentIndex(-1)
        combo.setEditText(text)
        combo.blockSignals(False)

    def clear(self) -> None:
        """Empty the field and drop the pattern, without reading the list
        again."""
        self._timer.stop()
        self._pattern = None
        combo = self._ui.cmbSidecarFilter
        combo.blockSignals(True)
        combo.setEditText("")
        combo.lineEdit().setStyleSheet("")
        combo.blockSignals(False)
