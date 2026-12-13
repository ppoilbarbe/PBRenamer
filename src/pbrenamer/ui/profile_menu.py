"""Profile menu: choose, create, duplicate, rename and delete a profile."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QInputDialog, QLineEdit, QMainWindow, QMessageBox

from pbrenamer import profiles

_log = logging.getLogger(__name__)


class ProfileMenu(QObject):
    """Drive the Profile menu.  The window performs the switch to another
    profile, which concerns every part of it."""

    switch_requested = Signal(str)
    # Before a duplicate or a rename: the current state must be saved in the
    # profile first.
    save_requested = Signal()
    # The current profile was renamed: its directory has moved.
    renamed = Signal()
    status_message = Signal(str)

    def __init__(self, ui, parent: QMainWindow) -> None:
        super().__init__(parent)
        self._ui = ui
        self._window = parent
        self._profile_actions: list = []
        self._ui.actionProfileNew.triggered.connect(self._on_profile_new)
        self._ui.actionProfileDuplicate.triggered.connect(self._on_profile_duplicate)
        self._ui.actionProfileRename.triggered.connect(self._on_profile_rename)
        self._ui.actionProfileDelete.triggered.connect(self._on_profile_delete)
        self._ui.menuProfile.aboutToShow.connect(self._build_profile_menu)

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
            action.triggered.connect(
                lambda _checked, n=name: self.switch_requested.emit(n)
            )
            self._profile_actions.append(action)

    def _ask_profile_name(self, title: str, label: str, text: str = "") -> str | None:
        name, ok = QInputDialog.getText(
            self._window, title, label, QLineEdit.EchoMode.Normal, text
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
            QMessageBox.warning(self._window, title, str(exc))
            return
        self.switch_requested.emit(name)

    def _on_profile_duplicate(self) -> None:
        title = _("Duplicate profile")
        source = profiles.current()
        name = self._ask_profile_name(
            title, _("New profile name (copy of “{source}”):").format(source=source)
        )
        if name is None:
            return
        self.save_requested.emit()
        try:
            profiles.validate_new_name(name)
            profiles.duplicate(source, name)
        except profiles.ProfileError as exc:
            QMessageBox.warning(self._window, title, str(exc))
            return
        self.switch_requested.emit(name)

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
        self.save_requested.emit()
        try:
            profiles.validate_new_name(name)
            profiles.rename(old, name)
        except profiles.ProfileError as exc:
            QMessageBox.warning(self._window, title, str(exc))
            return
        _log.info("Profile renamed: %s -> %s", old, name)
        self.renamed.emit()
        self.status_message.emit(
            _("Profile “{old}” renamed to “{name}”.").format(old=old, name=name)
        )

    def _on_profile_delete(self) -> None:
        title = _("Delete profile")
        # Hidden profiles are never offered: they stay hidden.
        names = profiles.list_profiles()
        if len(names) < 2:
            QMessageBox.information(
                self._window,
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
            self._window, title, _("Profile to delete:"), names, index, False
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
            self._window,
            title,
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if name == current:
            self.switch_requested.emit(
                profiles.fallback([n for n in names if n != name])
            )
        profiles.delete(name)
        self.status_message.emit(_("Profile “{name}” deleted.").format(name=name))
