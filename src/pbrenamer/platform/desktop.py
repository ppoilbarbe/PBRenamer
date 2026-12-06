"""Desktop integration for the current user: ``--install-desktop-entry``.

- Linux (XDG): a menu entry and icon, declared for folders and files, plus
  "Open with PBRenamer" context menu actions for Nemo, Dolphin and
  Caja / PCManFM.  pip installs cannot register themselves in the
  application menu (no post-install hook), hence this opt-in command.
- Windows: Explorer context menu verbs, the ``Applications`` registration
  and a Start menu shortcut, all per user (see ``_desktop_windows``).
- macOS: nothing to install, the ``.app`` bundle declares its document
  types itself (``pbrenamer.spec``).
"""

from __future__ import annotations

import gettext
import os
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pbrenamer import resources

_DOMAIN = "pbrenamer"
# platform/desktop.py -> platform/ -> pbrenamer/ -> locale/  (mirrors i18n.py,
# duplicated rather than imported so this module stays Qt-free — it must run
# before i18n.setup()/QApplication exist, same constraint as --help-search).
_LOCALE_DIR = Path(__file__).resolve().parent.parent / "locale"

# Kept as plain text (not wrapped in `_()`) and matched verbatim against the
# existing msgid from about_dialog_ui.py, so every language already has a
# translated msgstr — no new translation work needed.
_DESCRIPTION = "A graphical batch file renaming utility."

# Label of the Nemo context menu action; same verbatim-reuse rule as above
# (msgid from ui/file_actions.py, formatted with the application name).
_OPEN_WITH = "Open with {app}"
_APP_NAME = "PBRenamer"

# Offer PBRenamer in the file manager's "Open With" context menu for folders
# and for any file (every file type derives from application/octet-stream).
# A file opens PBRenamer on its folder (see main_window._nearest_existing_dir).
# Some file managers (Nemo) only list there the applications declared for the
# exact type of a file, hence the additional context menu actions below.
_MIME_TYPES = ("inode/directory", "application/octet-stream")


def _localized(key: str, msgid: str, **fmt: str) -> list[str]:
    """Return ["<key>=...", "<key>[fr]=...", ...] for *msgid*, formatted with
    *fmt*, in every catalogue that actually translates it (skips languages
    with no .mo, and any whose translation is identical to the default,
    e.g. English)."""
    default = msgid.format(**fmt)
    lines = [f"{key}={default}"]
    for mo_path in sorted(_LOCALE_DIR.glob("*/LC_MESSAGES/pbrenamer.mo")):
        lang = mo_path.parts[-3]
        try:
            t = gettext.translation(
                _DOMAIN, localedir=str(_LOCALE_DIR), languages=[lang]
            )
        except FileNotFoundError:
            continue
        translated = t.gettext(msgid).format(**fmt)
        if translated != default:
            lines.append(f"{key}[{lang}]={translated}")
    return lines


def _localized_comments() -> list[str]:
    """Return ["Comment=...", "Comment[fr]=...", ...] for `_DESCRIPTION`."""
    return _localized("Comment", _DESCRIPTION)


def _desktop_exec_arg(path: str) -> str:
    """Quote *path* for the Exec key of a desktop-entry style file.

    The Desktop Entry spec requires `"`, `` ` ``, `$` and `\\` to be escaped
    inside a quoted argument, and the key file format doubles backslashes
    once more."""
    if re.fullmatch(r"[\w/.+@-]+", path):
        return path
    escaped = path.replace("\\", "\\\\\\\\")
    escaped = re.sub(r'(["`$])', r"\\\\\1", escaped)
    return f'"{escaped}"'


def _desktop_entry_content(exec_path: str) -> str:
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        f"Name={_APP_NAME}",
        *_localized_comments(),
        f"Exec={_desktop_exec_arg(exec_path)} %f",
        "Icon=pbrenamer",
        "Categories=Utility;FileTools;",
        f"MimeType={';'.join(_MIME_TYPES)};",
        "Terminal=false",
        "",
    ]
    return "\n".join(lines)


def _nemo_action_content(exec_path: str) -> str:
    """Nemo context menu action: "Open with PBRenamer" on a single file or
    folder, at the top level of the menu."""
    lines = [
        "[Nemo Action]",
        *_localized("Name", _OPEN_WITH, app=_APP_NAME),
        *_localized_comments(),
        f"Exec={shlex.quote(exec_path)} %F",
        # Nemo inserts paths unquoted by default: a name with spaces would be
        # split into several arguments.
        "Quote=double",
        "Icon-Name=pbrenamer",
        "Selection=s",
        "Extensions=any;",
        "",
    ]
    return "\n".join(lines)


def _dolphin_service_menu_content(exec_path: str) -> str:
    """Dolphin (KDE) service menu: "Open with PBRenamer" on a single file or
    folder, at the top level of the context menu."""
    lines = [
        "[Desktop Entry]",
        "Type=Service",
        "MimeType=all/all;",
        "Actions=openWithPBRenamer;",
        "X-KDE-ServiceTypes=KonqPopupMenu/Plugin",
        "X-KDE-Priority=TopLevel",
        "X-KDE-MaxNumberOfUrls=1",
        "",
        "[Desktop Action openWithPBRenamer]",
        *_localized("Name", _OPEN_WITH, app=_APP_NAME),
        "Icon=pbrenamer",
        f"Exec={_desktop_exec_arg(exec_path)} %f",
        "",
    ]
    return "\n".join(lines)


def _file_manager_action_content(exec_path: str) -> str:
    """FileManager-Actions entry, read by Caja (MATE) and PCManFM / PCManFM-Qt
    (LXDE / LXQt): "Open with PBRenamer" on a single file or folder."""
    lines = [
        "[Desktop Entry]",
        "Type=Action",
        *_localized("Name", _OPEN_WITH, app=_APP_NAME),
        *_localized("Tooltip", _DESCRIPTION),
        "Icon=pbrenamer",
        "Profiles=default;",
        "",
        "[X-Action-Profile default]",
        f"Exec={_desktop_exec_arg(exec_path)} %f",
        "MimeTypes=all/all;",
        "SelectionCount==1",
        "",
    ]
    return "\n".join(lines)


@dataclass(frozen=True)
class _MenuIntegration:
    """A file manager context menu action, installed next to the .desktop
    entry.

    Always installed, whatever file managers this machine has: the data dir
    follows the account, which may be shared (e.g. an NFS home) with machines
    running another file manager. Each file is only read by its own file
    manager."""

    label: str
    rel_path: tuple[str, ...]  # under XDG_DATA_HOME
    content: Callable[[str], str]
    executable: bool = False

    def path(self, data_home: Path) -> Path:
        return data_home.joinpath(*self.rel_path)


_MENU_INTEGRATIONS = (
    _MenuIntegration(
        label="Nemo action",
        rel_path=("nemo", "actions", "pbrenamer.nemo_action"),
        content=_nemo_action_content,
    ),
    _MenuIntegration(
        label="Dolphin service menu",
        rel_path=("kio", "servicemenus", "pbrenamer.desktop"),
        content=_dolphin_service_menu_content,
        # KDE ignores a service menu in the user's data dir unless it is
        # executable.
        executable=True,
    ),
    _MenuIntegration(
        label="Caja / PCManFM action",
        rel_path=("file-manager", "actions", "pbrenamer.desktop"),
        content=_file_manager_action_content,
    ),
)


def _resolve_executable() -> str | None:
    """Return the absolute path to the running `pbrenamer` script, if any.

    `sys.argv[0]` is the script that was actually resolved on PATH to launch
    this process. It is unusable when running via `python -m pbrenamer`
    (points at `__main__.py`), in which case fall back to a PATH lookup.
    """
    if getattr(sys, "frozen", False):  # PyInstaller executable
        return sys.executable
    script = Path(sys.argv[0])
    if script.suffix != ".py" and script.is_file():
        return str(script.resolve())
    return shutil.which("pbrenamer")


def _xdg_data_home() -> Path:
    val = os.environ.get("XDG_DATA_HOME", "")
    p = Path(val) if val else None
    return p if (p and p.is_absolute()) else Path.home() / ".local" / "share"


def _paths(data_home: Path) -> tuple[Path, Path]:
    """Return (desktop_file_path, icon_path) for *data_home*."""
    return (
        data_home / "applications" / "pbrenamer.desktop",
        data_home / "icons" / "hicolor" / "scalable" / "apps" / "pbrenamer.svg",
    )


def _refresh_caches(data_home: Path) -> None:
    """Best-effort refresh of the desktop/icon caches; missing tools are fine."""
    for cmd, arg in (
        ("update-desktop-database", str(data_home / "applications")),
        ("gtk-update-icon-cache", str(data_home / "icons" / "hicolor")),
    ):
        resolved = shutil.which(cmd)
        if resolved:
            subprocess.run([resolved, arg], check=False, capture_output=True)


_MACOS_MESSAGE = (
    "error: nothing to install on macOS: the PBRenamer .app bundle "
    "integrates with the Finder by itself (Open With, drop on its Dock icon)"
)


def _unsupported_message() -> str:
    return f"error: desktop integration is not supported on {sys.platform}"


def _ui_gettext() -> Callable[[str], str]:
    """Return the gettext function of the language PBRenamer uses (settings
    override, else the system language); identity when none applies."""
    try:
        from pbrenamer import i18n  # noqa: PLC0415 — Qt only needed here

        lang = i18n.ui_language()
    except (ImportError, OSError):
        return lambda msgid: msgid
    try:
        t = gettext.translation(_DOMAIN, localedir=str(_LOCALE_DIR), languages=[lang])
    except FileNotFoundError:
        return lambda msgid: msgid
    return t.gettext


def _install_windows(exec_path: str) -> tuple[bool, str]:
    from pbrenamer.platform import _desktop_windows  # noqa: PLC0415

    tr = _ui_gettext()
    label = tr(_OPEN_WITH).format(app=_APP_NAME)
    try:
        lines = _desktop_windows.install(exec_path, label, tr(_DESCRIPTION))
    except OSError as exc:
        return False, f"error: registry update failed: {exc}"
    return True, "\n".join(lines)


def install_desktop_entry() -> tuple[bool, str]:
    """Install the desktop integration for the current user (Linux, Windows).

    Returns (success, message) — the message is meant to be printed as-is.
    """
    is_linux = sys.platform.startswith("linux")
    if sys.platform == "darwin":
        return False, _MACOS_MESSAGE
    if not is_linux and sys.platform != "win32":
        return False, _unsupported_message()

    exec_path = _resolve_executable()
    if exec_path is None:
        return False, (
            "error: could not locate the 'pbrenamer' executable on PATH "
            "— desktop entry installation aborted"
        )
    if not is_linux:
        return _install_windows(exec_path)

    data_home = _xdg_data_home()
    desktop_path, icon_path = _paths(data_home)
    desktop_path.parent.mkdir(parents=True, exist_ok=True)
    icon_path.parent.mkdir(parents=True, exist_ok=True)

    shutil.copyfile(resources.path("pbrenamer.svg"), icon_path)

    desktop_path.write_text(_desktop_entry_content(exec_path), encoding="utf-8")
    desktop_path.chmod(0o755)
    messages = [f"Desktop entry installed: {desktop_path}"]

    for menu in _MENU_INTEGRATIONS:
        menu_path = menu.path(data_home)
        menu_path.parent.mkdir(parents=True, exist_ok=True)
        menu_path.write_text(menu.content(exec_path), encoding="utf-8")
        if menu.executable:
            menu_path.chmod(0o755)
        messages.append(f"{menu.label} installed: {menu_path}")

    _refresh_caches(data_home)

    return True, "\n".join(messages)


def uninstall_desktop_entry() -> tuple[bool, str]:
    """Remove what `install_desktop_entry` installed.

    Returns (success, message) — the message is meant to be printed as-is.
    Removing an entry that was never installed is not an error.
    """
    if sys.platform == "darwin":
        return False, _MACOS_MESSAGE
    if sys.platform == "win32":
        from pbrenamer.platform import _desktop_windows  # noqa: PLC0415

        try:
            lines = _desktop_windows.uninstall()
        except OSError as exc:
            return False, f"error: registry update failed: {exc}"
        if lines:
            return True, "\n".join(lines)
        return True, "No desktop integration found (nothing to remove)."
    if not sys.platform.startswith("linux"):
        return False, _unsupported_message()

    data_home = _xdg_data_home()
    desktop_path, icon_path = _paths(data_home)

    removed = False
    menu_paths = [menu.path(data_home) for menu in _MENU_INTEGRATIONS]
    for target in (desktop_path, icon_path, *menu_paths):
        if target.is_file():
            target.unlink()
            removed = True

    _refresh_caches(data_home)

    if removed:
        return True, f"Desktop entry removed: {desktop_path}"
    return True, "No desktop entry found (nothing to remove)."
