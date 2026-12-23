"""Options above the file list: the extension and sidecar modes of the active
rule mode, the display options and the option values saved with the
profile."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal

import pbrenamer.settings as _cfg
from pbrenamer import profiles
from pbrenamer.ui.action_bar import ActionBar
from pbrenamer.ui.file_list import FileListController
from pbrenamer.ui.presets import resolve_extension_mode
from pbrenamer.ui.rule_panel_schema import SchemaRulePanel

_log = logging.getLogger(__name__)

PATTERN_TAB, SCHEMA_TAB = 0, 1
TAB_OF_MODE = {"pattern": PATTERN_TAB, "schema": SCHEMA_TAB}


class OptionBar(QObject):
    """Drive the options of the toolbars.

    The extension and sidecar modes show the values of the active rule tab:
    those of the Pattern tab are kept aside while the Schema tab is active.
    """

    # The extension and sidecar modes of the active tab are shown.
    mode_applied = Signal()

    def __init__(
        self,
        ui,
        files: FileListController,
        schema: SchemaRulePanel,
        actions: ActionBar,
        parent: QObject,
    ) -> None:
        super().__init__(parent)
        self._ui = ui
        self._files = files
        self._schema = schema
        self._actions = actions
        # Extension and sidecar modes of the Pattern tab while the toolbar
        # shows those of the Schema tab; None while it shows its own.
        self._pattern_values: tuple[str, bool] | None = None
        # Whether the profile allows the mode of the active tab.
        self._mode_enabled = True

        self._ui.tabRules.currentChanged.connect(self._on_mode_changed)
        self._ui.cmbExtensionMode.currentIndexChanged.connect(
            self._on_toolbar_mode_value_changed
        )
        self._ui.chkSidecarMode.toggled.connect(self._on_toolbar_mode_value_changed)
        self._ui.chkThumbnails.toggled.connect(self._on_thumbnails_toggled)
        self._ui.chkDates.toggled.connect(self._on_dates_toggled)

    def schema_mode(self) -> bool:
        return self._ui.tabRules.currentIndex() == SCHEMA_TAB

    def mode_enabled(self) -> bool:
        """Whether the profile allows renaming with the active tab."""
        return self._mode_enabled

    def leave_disabled_mode(self) -> None:
        """Show the other tab when the profile disables the active one."""
        data = profiles.load()
        mode = "schema" if self.schema_mode() else "pattern"
        if not profiles.mode_enabled(data, mode):
            self._ui.tabRules.setCurrentIndex(TAB_OF_MODE[data["rename_modes"]])

    def _apply_enabled_modes(self) -> None:
        """Disable the content of the tab whose mode the profile disables and
        say why there; nothing can be previewed or renamed from that tab."""
        data = profiles.load()
        pattern = profiles.mode_enabled(data, "pattern")
        schema = profiles.mode_enabled(data, "schema")
        self._ui.frmPattern.setEnabled(pattern)
        self._ui.wdgPatternDisabled.setVisible(not pattern)
        self._schema.setEnabled(schema)
        self._ui.wdgSchemaDisabled.setVisible(not schema)
        self._mode_enabled = schema if self.schema_mode() else pattern
        self._actions.set_preview_enabled(self._mode_enabled)
        if not self._mode_enabled:
            self._files.clear_preview()

    # ── Rule mode (Pattern / Schema tabs) ─────────────────────────────────────

    def _on_mode_changed(self, index: int) -> None:
        data = profiles.load()
        data["mode"] = "schema" if index == SCHEMA_TAB else "pattern"
        profiles.save(data)
        _log.info("Rule mode: %s", data["mode"])
        if not self.apply_mode_state() and self._files.current_dir:
            self._files.reload()

    def apply_mode_state(self) -> bool:
        """Show the extension and sidecar modes of the active rule mode, and
        enable its controls.  Return True when the file list was reloaded
        (the sidecar mode changed)."""
        self._apply_enabled_modes()
        schema = self.schema_mode()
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
        self.mode_applied.emit()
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

    # ── Display options (current profile) ─────────────────────────────────────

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

    # ── Option values saved with the profile ──────────────────────────────────

    def collect_state(self) -> dict:
        """The option values to save in the profile; its extension and
        sidecar modes are those of the Pattern tab."""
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

    def save_state(self) -> None:
        """Save the option values in the profile, when the settings ask so."""
        if _cfg.get_restore_toolbar_state():
            _cfg.set_toolbar_state(self.collect_state())

    def restore_state(self) -> None:
        """Restore the option values of the last session; its extension and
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
        self.apply_mode_state()
