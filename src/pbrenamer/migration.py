"""One-time migrations into profiles, run when ``profiles/`` is created.

- ``migrate_v1`` copies the PBRenamer 1.x settings (pattern presets, sidecar
  configuration, last directory, toolbar state) into the ``default`` profile.
  The original files are left in place; at a later start the GUI offers
  to delete them (``v1_leftovers``, ``remove_v1_leftovers``) unless the
  user asked to keep them (``keep_v1_leftovers``).
- ``spread_global_shortcuts`` copies the directory shortcuts once shared by
  every profile (``shortcuts.json`` at the top of the configuration
  directory) into each profile that has none, then deletes the shared file.
  Run at every start while the shared file exists.
"""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from PySide6.QtCore import QSettings

from pbrenamer import profiles

_log = logging.getLogger(__name__)

_CONF_FILE = "pbrenamer.conf"
_PATTERN_FILES = ("search.json", "replace.json", "saves.json")
_SIDECAR_FILE = "sidecar_config.json"
# Created in the configuration directory when the user keeps the 1.x files.
V1_KEEP_MARKER = "keep_v1_files"
# pbrenamer.conf keys of the 1.x settings now stored in the profiles.
_V1_CONF_KEYS = ("behaviour/last_dir", "behaviour/toolbar_state")


def _ini(path: Path) -> QSettings:
    return QSettings(str(path), QSettings.Format.IniFormat)


# ── PBRenamer 1.x ─────────────────────────────────────────────────────────────


def migrate_v1(config_home: Path, profile_dir: Path) -> None:
    """Copy the 1.x settings of *config_home* into the profile *profile_dir*."""
    profile_dir.mkdir(parents=True, exist_ok=True)
    for name in _PATTERN_FILES:
        src = config_home / "patterns" / name
        if src.is_file():
            (profile_dir / "patterns").mkdir(exist_ok=True)
            shutil.copy2(src, profile_dir / "patterns" / name)
    if (config_home / _SIDECAR_FILE).is_file():
        shutil.copy2(config_home / _SIDECAR_FILE, profile_dir / _SIDECAR_FILE)

    data = profiles.merge_defaults({})
    conf = config_home / _CONF_FILE
    if conf.is_file():
        qs = _ini(conf)
        data["last_dir"] = str(qs.value("behaviour/last_dir", ""))
        try:
            toolbar_state = json.loads(str(qs.value("behaviour/toolbar_state", "")))
        except ValueError:
            toolbar_state = None
        if isinstance(toolbar_state, dict):
            data["toolbar_state"] = toolbar_state
    profiles.write_profile(profile_dir, data)


def v1_leftovers(config_home: Path) -> list[Path]:
    """Return the 1.x files still present in *config_home*, or an empty list
    if there are none or the user chose to keep them."""
    if (config_home / V1_KEEP_MARKER).exists():
        return []
    candidates = [config_home / "patterns" / name for name in _PATTERN_FILES]
    candidates.append(config_home / _SIDECAR_FILE)
    return [path for path in candidates if path.is_file()]


def remove_v1_leftovers(config_home: Path, paths: list[Path]) -> list[Path]:
    """Delete the 1.x *paths*, the empty ``patterns`` directory and the 1.x
    keys of ``pbrenamer.conf``.  Return the paths that could not be deleted."""
    failed = []
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            _log.warning("cannot delete %s: %s", path, exc)
            failed.append(path)
    try:
        (config_home / "patterns").rmdir()
    except OSError:
        pass  # absent, or holds other files
    conf = config_home / _CONF_FILE
    if conf.is_file():
        qs = _ini(conf)
        for key in _V1_CONF_KEYS:
            qs.remove(key)
        qs.sync()
    return failed


def keep_v1_leftovers(config_home: Path) -> None:
    """Remember that the user keeps the 1.x files: no more question."""
    config_home.mkdir(parents=True, exist_ok=True)
    (config_home / V1_KEEP_MARKER).write_text(
        "The PBRenamer 1.x files of this directory are kept on purpose.\n"
        "Delete this file to be offered their deletion again.\n",
        encoding="utf-8",
    )


# ── Shared shortcuts ──────────────────────────────────────────────────────────


def spread_global_shortcuts(config_home: Path, profiles_root: Path) -> None:
    """Copy *config_home*'s ``shortcuts.json`` into every profile of
    *profiles_root* (hidden ones included) that has no shortcuts of its own,
    then delete it.  The shared file is kept if a copy fails, so that the
    next start tries again."""
    src = config_home / profiles.SHORTCUTS_FILE
    if not src.is_file():
        return
    ok = True
    for profile_dir in sorted(profiles_root.iterdir()):
        if not (profile_dir.is_dir() and profiles.is_valid_name(profile_dir.name)):
            continue
        dest = profile_dir / profiles.SHORTCUTS_FILE
        if dest.exists():
            continue
        try:
            shutil.copy2(src, dest)
        except OSError as exc:
            _log.warning("cannot copy %s to %s: %s", src, dest, exc)
            ok = False
    if not ok:
        return
    try:
        src.unlink()
    except OSError as exc:
        _log.warning("cannot delete %s: %s", src, exc)
    else:
        _log.info("Shortcuts of %s copied into every profile", src)
