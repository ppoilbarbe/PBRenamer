"""Windows desktop integration for the current user (no administrator rights).

- Explorer context menu: "Open with PBRenamer" on a file, on a folder, and
  on the background of a folder (classic verbs under
  ``HKCU\\Software\\Classes``; on Windows 11 they are under "Show more
  options");
- ``Applications\\<exe>``: the program known to "Open with" by its name;
- a Start menu shortcut, created through PowerShell (``WScript.Shell``),
  since Python cannot write a ``.lnk`` by itself.

The registry has no per-language values: the label is written in the
language PBRenamer uses when the command is run.

Every function takes the registry module as *reg* (``winreg`` by default),
so that the logic can be tested on any platform.
"""

from __future__ import annotations

import ntpath
import os
import subprocess
from pathlib import Path
from types import ModuleType

_CLASSES = r"Software\Classes"
_VERB = "PBRenamer"
_SHORTCUT_NAME = "PBRenamer.lnk"

# (parent key under Software\Classes, argument of the command)
_VERB_PARENTS = (
    ("*", "%1"),  # any file
    ("Directory", "%1"),  # a folder
    (r"Directory\Background", "%V"),  # the background of the open folder
)

# SHChangeNotify: tell the Explorer that associations changed.
_SHCNE_ASSOCCHANGED = 0x08000000
_SHCNF_IDLIST = 0x0000


def _winreg(reg: ModuleType | None) -> ModuleType:
    if reg is not None:
        return reg
    import winreg  # noqa: PLC0415 — Windows only

    return winreg


def _verb_keys() -> list[tuple[str, str]]:
    """Return (verb key, command argument) for every context menu verb."""
    return [
        (rf"{_CLASSES}\{parent}\shell\{_VERB}", arg) for parent, arg in _VERB_PARENTS
    ]


def _app_key(exe_path: str) -> str:
    return rf"{_CLASSES}\Applications\{ntpath.basename(exe_path)}"


def _pbrenamer_app_keys(reg: ModuleType) -> list[str]:
    r"""Return the ``Applications\pbrenamer*.exe`` keys, of any version (the
    executable name holds the version)."""
    parent = rf"{_CLASSES}\Applications"
    names = []
    try:
        with reg.OpenKeyEx(reg.HKEY_CURRENT_USER, parent, 0, reg.KEY_READ) as h:
            index = 0
            while True:
                try:
                    names.append(reg.EnumKey(h, index))
                except OSError:
                    break
                index += 1
    except FileNotFoundError:
        return []
    return [
        rf"{parent}\{name}"
        for name in names
        if name.lower().startswith("pbrenamer") and name.lower().endswith(".exe")
    ]


def _command(exe_path: str, arg: str) -> str:
    return f'"{exe_path}" "{arg}"'


def _set(reg: ModuleType, key: str, values: dict[str, str]) -> None:
    with reg.CreateKeyEx(reg.HKEY_CURRENT_USER, key, 0, reg.KEY_WRITE) as handle:
        for name, value in values.items():
            reg.SetValueEx(handle, name, 0, reg.REG_SZ, value)


def _delete_tree(reg: ModuleType, key: str) -> bool:
    """Delete *key* and its subkeys; return False when it did not exist."""
    try:
        with reg.OpenKeyEx(
            reg.HKEY_CURRENT_USER, key, 0, reg.KEY_READ | reg.KEY_WRITE
        ) as handle:
            while True:
                try:
                    sub = reg.EnumKey(handle, 0)
                except OSError:
                    break
                _delete_tree(reg, rf"{key}\{sub}")
        reg.DeleteKey(reg.HKEY_CURRENT_USER, key)
    except FileNotFoundError:
        return False
    return True


def _notify_shell() -> None:
    """Best effort: make the Explorer reload the associations."""
    try:
        import ctypes  # noqa: PLC0415

        ctypes.windll.shell32.SHChangeNotify(  # type: ignore[attr-defined]
            _SHCNE_ASSOCCHANGED, _SHCNF_IDLIST, None, None
        )
    except (AttributeError, OSError):
        pass


def shortcut_path() -> Path | None:
    """Return the Start menu shortcut path, None without ``%APPDATA%``."""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    return (
        Path(appdata)
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / _SHORTCUT_NAME
    )


def _create_shortcut(exe_path: str, link: Path, description: str) -> bool:
    """Create *link* to *exe_path* with PowerShell; return True on success.

    The values are passed as environment variables, never spliced into the
    script, so that no path needs quoting."""
    script = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:PBR_LNK);"
        "$s.TargetPath = $env:PBR_EXE;"
        "$s.IconLocation = $env:PBR_EXE + ',0';"
        "$s.Description = $env:PBR_DESC;"
        "$s.Save()"
    )
    env = dict(os.environ, PBR_LNK=str(link), PBR_EXE=exe_path, PBR_DESC=description)
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            env=env,
            check=False,
            capture_output=True,
        )
    except OSError:
        return False
    return result.returncode == 0 and link.is_file()


def install(
    exe_path: str, label: str, description: str, reg: ModuleType | None = None
) -> list[str]:
    """Register the context menu verbs, the application and the Start menu
    shortcut; return the lines to print."""
    reg = _winreg(reg)
    icon = f"{exe_path},0"
    messages = []
    for key, arg in _verb_keys():
        _set(
            reg,
            key,
            {
                "": label,
                "MUIVerb": label,
                "Icon": icon,
                # Hidden when several items are selected: PBRenamer opens one.
                "MultiSelectModel": "Single",
            },
        )
        _set(reg, rf"{key}\command", {"": _command(exe_path, arg)})
    messages.append(f"Explorer context menu installed: HKCU\\{_verb_keys()[0][0]}")
    app_key = _app_key(exe_path)
    for stale in _pbrenamer_app_keys(reg):  # previous versions
        if stale.lower() != app_key.lower():
            _delete_tree(reg, stale)
    _set(reg, app_key, {"FriendlyAppName": "PBRenamer"})
    _set(reg, rf"{app_key}\shell\open\command", {"": _command(exe_path, "%1")})
    messages.append(f"Application registered: HKCU\\{app_key}")
    _notify_shell()

    link = shortcut_path()
    if link is not None and _create_shortcut(exe_path, link, description):
        messages.append(f"Start menu shortcut installed: {link}")
    else:
        messages.append("warning: the Start menu shortcut could not be created")
    return messages


def uninstall(reg: ModuleType | None = None) -> list[str]:
    """Remove what `install` added, for any version of the executable;
    return the lines to print (empty when nothing was installed)."""
    reg = _winreg(reg)
    messages = []
    removed = [key for key, _arg in _verb_keys() if _delete_tree(reg, key)]
    if removed:
        messages.append(f"Explorer context menu removed: HKCU\\{removed[0]}")
    for app_key in _pbrenamer_app_keys(reg):
        _delete_tree(reg, app_key)
        messages.append(f"Application unregistered: HKCU\\{app_key}")
    link = shortcut_path()
    if link is not None and link.is_file():
        link.unlink()
        messages.append(f"Start menu shortcut removed: {link}")
    if messages:
        _notify_shell()
    return messages
