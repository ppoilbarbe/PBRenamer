"""Tests for pbrenamer.migration — 1.x settings and shared shortcuts.

Runs on anonymised copies of real configurations (``tests/data/``), always
through a scratch configuration directory.
"""

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

from pbrenamer import migration, profiles, settings
from pbrenamer.ui.presets import PatternPresets
from pbrenamer.ui.window_state import WindowState

DATA = Path(__file__).parent / "data"


def _fingerprint(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): (
            hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
        )
        for p in sorted(root.rglob("*"))
    }


@pytest.fixture
def v1_config(config_dir):
    """Scratch config directory holding a PBRenamer 1.x configuration."""
    shutil.copytree(DATA / "pbrenamer_v1_config", config_dir, dirs_exist_ok=True)
    settings.configure(config_dir)
    return config_dir


def _profile(config_dir, name):
    return profiles.read_profile(config_dir / "profiles" / name)


def _sidecars(name):
    profiles.use(name, remember=False)
    return settings.get_sidecar_settings()


# ---------------------------------------------------------------------------
# PBRenamer 1.x
# ---------------------------------------------------------------------------


class TestMigrateV1:
    def test_presets_copied(self, v1_config):
        presets = PatternPresets()
        assert presets.get_replace() == ["20{1} - Bilan", "{1}"]
        assert presets.get_search()[1] == ("regex", "^IMG_(\\d+)")
        assert list(presets.get_saves()) == ["multi_french", "photos"]

    def test_sidecar_config_copied(self, v1_config):
        assert settings.get_sidecar_suffixes("image") == [
            "xmp",
            "info.json",
            "prompt.txt",
        ]

    def test_last_dir_and_toolbar_state(self, v1_config):
        assert settings.get_last_dir() == "/home/user/Catalogue/reel"
        assert settings.get_toolbar_state() == {
            "mode": 0,
            "recursive": False,
            "extension_mode": "keep",
            "sidecar_mode": True,
            "auto_preview": False,
            "filter": "",
        }
        assert profiles.load()["mode"] == "pattern"

    def test_globals_unchanged(self, v1_config):
        assert settings.get_extension_normalization() == [
            ("jpeg", "jpg"),
            ("yml", "yaml"),
        ]
        assert settings.get_shortcuts()[1] == (
            "Vidéo fête 2026",
            "/home/user/Documents/Vidéo fête 2026",
        )
        assert settings.get_restore_last_dir() is True
        assert WindowState().load_geometry("settings_dialog") == (95, 84, 866, 480)

    def test_originals_left_in_place(self, v1_config):
        before = _fingerprint(DATA / "pbrenamer_v1_config")
        # The shared shortcuts move into the profiles (TestSpreadShortcuts).
        del before["shortcuts.json"]
        profiles.current()
        after = {
            k: v for k, v in _fingerprint(v1_config).items() if "profiles" not in k
        }
        assert after == before

    def test_profile_changes_do_not_touch_originals(self, v1_config):
        PatternPresets().add_replace("new")
        original = json.loads((v1_config / "patterns" / "replace.json").read_text())
        assert original == ["20{1} - Bilan", "{1}"]

    def test_empty_config(self, config_dir):
        assert profiles.load() == profiles.DEFAULTS
        assert not (config_dir / "profiles" / "default" / "patterns").exists()

    def test_invalid_toolbar_state(self, config_dir):
        qs = QSettings(str(config_dir / "pbrenamer.conf"), QSettings.Format.IniFormat)
        qs.setValue("behaviour/toolbar_state", "not json")
        qs.sync()
        assert profiles.load()["toolbar_state"] == {}

    def test_non_dict_toolbar_state(self, config_dir):
        qs = QSettings(str(config_dir / "pbrenamer.conf"), QSettings.Format.IniFormat)
        qs.setValue("behaviour/toolbar_state", "[1]")
        qs.sync()
        assert profiles.load()["toolbar_state"] == {}


class TestSpreadShortcuts:
    """The shortcuts.json shared by every profile is copied into each one."""

    SHARED = [{"name": "Shared", "path": "/shared"}]
    OWN = [{"name": "Own", "path": "/own"}]

    @pytest.fixture
    def config(self, config_dir):
        """Profiles default, other, .hidden; "other" has its own shortcuts;
        the shared shortcuts.json is added afterwards (2.x configuration)."""
        profiles.create("other")
        profiles.create(".hidden")
        root = config_dir / "profiles"
        (root / "other" / "shortcuts.json").write_text(json.dumps(self.OWN))
        (config_dir / "shortcuts.json").write_text(json.dumps(self.SHARED))
        settings.configure(config_dir)
        return config_dir

    def _read(self, config_dir, name):
        path = config_dir / "profiles" / name / "shortcuts.json"
        return json.loads(path.read_text())

    def test_copied_into_every_profile(self, config):
        profiles.current()
        assert self._read(config, "default") == self.SHARED
        assert self._read(config, ".hidden") == self.SHARED

    def test_own_shortcuts_kept(self, config):
        profiles.current()
        assert self._read(config, "other") == self.OWN

    def test_shared_file_deleted(self, config):
        profiles.current()
        assert not (config / "shortcuts.json").exists()

    def test_kept_if_a_copy_fails(self, config, monkeypatch):
        def fail(src, dest):
            raise OSError("read-only")

        monkeypatch.setattr(migration.shutil, "copy2", fail)
        profiles.current()
        assert (config / "shortcuts.json").is_file()

    def test_files_and_invalid_dirs_skipped(self, config):
        (config / "profiles" / "notes.txt").write_text("")
        (config / "profiles" / "a b").mkdir()
        profiles.current()
        assert not (config / "profiles" / "a b" / "shortcuts.json").exists()
        assert not (config / "shortcuts.json").exists()

    def test_deletion_failure_logged(self, config, monkeypatch, caplog):
        def fail(self):
            raise OSError("busy")

        monkeypatch.setattr(Path, "unlink", fail)
        profiles.current()
        assert self._read(config, "default") == self.SHARED
        assert "cannot delete" in caplog.text

    def test_v1_shortcuts_in_default(self, v1_config):
        assert settings.get_shortcuts()[0][0]
        assert not (v1_config / "shortcuts.json").exists()


class TestV1Leftovers:
    @pytest.fixture
    def migrated(self, v1_config):
        """1.x configuration migrated at a previous start."""
        profiles.current()
        settings.configure(v1_config)
        return v1_config

    def test_created_this_run(self, v1_config):
        assert profiles.created_this_run()
        settings.configure(v1_config)
        assert not profiles.created_this_run()

    def test_listed(self, migrated):
        names = [p.relative_to(migrated) for p in migration.v1_leftovers(migrated)]
        assert names == [
            Path("patterns/search.json"),
            Path("patterns/replace.json"),
            Path("patterns/saves.json"),
            Path("sidecar_config.json"),
        ]

    def test_none_in_new_config(self, config_dir):
        assert migration.v1_leftovers(config_dir) == []

    def test_kept(self, migrated):
        migration.keep_v1_leftovers(migrated)
        assert (migrated / migration.V1_KEEP_MARKER).is_file()
        assert migration.v1_leftovers(migrated) == []
        assert (migrated / "sidecar_config.json").is_file()

    def test_removed(self, migrated):
        leftovers = migration.v1_leftovers(migrated)
        assert migration.remove_v1_leftovers(migrated, leftovers) == []
        assert migration.v1_leftovers(migrated) == []
        assert not (migrated / "patterns").exists()
        qs = QSettings(str(migrated / "pbrenamer.conf"), QSettings.Format.IniFormat)
        assert not qs.contains("behaviour/last_dir")
        assert not qs.contains("behaviour/toolbar_state")
        assert settings.get_restore_last_dir() is True
        # The profile keeps the migrated settings.
        assert settings.get_last_dir() == "/home/user/Catalogue/reel"
        assert PatternPresets().get_replace() == ["20{1} - Bilan", "{1}"]

    def test_other_pattern_files_kept(self, migrated):
        (migrated / "patterns" / "mine.txt").write_text("x")
        migration.remove_v1_leftovers(migrated, migration.v1_leftovers(migrated))
        assert (migrated / "patterns" / "mine.txt").is_file()

    def test_without_conf(self, config_dir):
        (config_dir / "sidecar_config.json").write_text("{}")
        leftovers = migration.v1_leftovers(config_dir)
        assert migration.remove_v1_leftovers(config_dir, leftovers) == []
        assert not (config_dir / "pbrenamer.conf").exists()

    def test_failure_reported(self, migrated, monkeypatch):
        target = migrated / "sidecar_config.json"
        real_unlink = Path.unlink

        def unlink(self, missing_ok=False):
            if self == target:
                raise PermissionError("denied")
            real_unlink(self, missing_ok=missing_ok)

        monkeypatch.setattr(Path, "unlink", unlink)
        leftovers = migration.v1_leftovers(migrated)
        assert migration.remove_v1_leftovers(migrated, leftovers) == [target]
        assert migration.v1_leftovers(migrated) == [target]
