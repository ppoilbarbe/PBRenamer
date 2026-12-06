"""Tests for pbrenamer.platform._desktop_windows, with a fake ``winreg``."""

from __future__ import annotations

from pathlib import Path

import pytest

from pbrenamer.platform import _desktop_windows as dw

EXE = r"C:\Tools\pbrenamer-2.6.0-windows-x86_64.exe"
CLASSES = r"Software\Classes"


class _Handle:
    def __init__(self, key: str) -> None:
        self.key = key

    def __enter__(self) -> _Handle:
        return self

    def __exit__(self, *exc) -> None:
        return None


class FakeReg:
    """The part of ``winreg`` the module uses: HKCU only, key names
    case-insensitive, DeleteKey refused while subkeys remain."""

    HKEY_CURRENT_USER = "HKCU"
    KEY_READ = 1
    KEY_WRITE = 2
    REG_SZ = 1

    def __init__(self) -> None:
        self.keys: dict[str, tuple[str, dict[str, str]]] = {}

    def _create(self, key: str) -> None:
        parts = key.split("\\")
        for i in range(1, len(parts) + 1):
            sub = "\\".join(parts[:i])
            self.keys.setdefault(sub.lower(), (sub, {}))

    def CreateKeyEx(self, root, key, reserved, access):  # noqa: N802
        self._create(key)
        return _Handle(key)

    def SetValueEx(self, handle, name, reserved, kind, value):  # noqa: N802
        self.keys[handle.key.lower()][1][name] = value

    def OpenKeyEx(self, root, key, reserved, access):  # noqa: N802
        if key.lower() not in self.keys:
            raise FileNotFoundError(key)
        return _Handle(key)

    def _children(self, key: str) -> list[str]:
        prefix = key.lower() + "\\"
        return sorted(
            name[len(prefix) :]
            for low, (name, _v) in self.keys.items()
            if low.startswith(prefix) and "\\" not in low[len(prefix) :]
        )

    def EnumKey(self, handle, index):  # noqa: N802
        children = self._children(handle.key)
        if index >= len(children):
            raise OSError("no more items")
        return children[index]

    def DeleteKey(self, root, key):  # noqa: N802
        if key.lower() not in self.keys:
            raise FileNotFoundError(key)
        if self._children(key):
            raise OSError("key has subkeys")
        del self.keys[key.lower()]

    def values(self, key: str) -> dict[str, str]:
        return self.keys[key.lower()][1]

    def has(self, key: str) -> bool:
        return key.lower() in self.keys


@pytest.fixture
def reg():
    return FakeReg()


@pytest.fixture(autouse=True)
def appdata(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    monkeypatch.setattr(dw, "_notify_shell", lambda: None)
    return tmp_path / "AppData"


@pytest.fixture
def shortcut_ok(monkeypatch):
    def fake(exe_path, link, description):
        link.parent.mkdir(parents=True, exist_ok=True)
        link.write_text("lnk")
        return True

    monkeypatch.setattr(dw, "_create_shortcut", fake)


class TestInstall:
    def test_context_menu_verbs(self, reg, shortcut_ok):
        dw.install(EXE, "Open with PBRenamer", "Renamer", reg)
        for parent, arg in (
            ("*", "%1"),
            ("Directory", "%1"),
            (r"Directory\Background", "%V"),
        ):
            key = rf"{CLASSES}\{parent}\shell\PBRenamer"
            values = reg.values(key)
            assert values[""] == "Open with PBRenamer"
            assert values["MUIVerb"] == "Open with PBRenamer"
            assert values["Icon"] == f"{EXE},0"
            assert values["MultiSelectModel"] == "Single"
            assert reg.values(rf"{key}\command")[""] == f'"{EXE}" "{arg}"'

    def test_application_registered(self, reg, shortcut_ok):
        dw.install(EXE, "Open with PBRenamer", "Renamer", reg)
        app = rf"{CLASSES}\Applications\pbrenamer-2.6.0-windows-x86_64.exe"
        assert reg.values(app)["FriendlyAppName"] == "PBRenamer"
        assert reg.values(rf"{app}\shell\open\command")[""] == f'"{EXE}" "%1"'

    def test_previous_version_registration_replaced(self, reg, shortcut_ok):
        old = rf"{CLASSES}\Applications\PBRenamer-2.5.0-windows-x86_64.exe"
        other = rf"{CLASSES}\Applications\notepad.exe"
        reg._create(rf"{old}\shell\open\command")
        reg._create(other)
        dw.install(EXE, "Open with PBRenamer", "Renamer", reg)
        assert not reg.has(old)
        assert reg.has(other)
        assert reg.has(rf"{CLASSES}\Applications\pbrenamer-2.6.0-windows-x86_64.exe")

    def test_shortcut_reported(self, reg, shortcut_ok, appdata):
        lines = dw.install(EXE, "Open with PBRenamer", "Renamer", reg)
        link = dw.shortcut_path()
        assert (
            link
            == (appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs")
            / "PBRenamer.lnk"
        )
        assert f"Start menu shortcut installed: {link}" in lines

    def test_shortcut_failure_is_a_warning(self, reg, monkeypatch):
        monkeypatch.setattr(dw, "_create_shortcut", lambda *a: False)
        lines = dw.install(EXE, "Open with PBRenamer", "Renamer", reg)
        assert any(line.startswith("warning:") for line in lines)
        assert reg.has(rf"{CLASSES}\*\shell\PBRenamer")

    def test_no_appdata_no_shortcut(self, reg, monkeypatch):
        monkeypatch.delenv("APPDATA")
        called = []
        monkeypatch.setattr(dw, "_create_shortcut", lambda *a: called.append(a))
        lines = dw.install(EXE, "Open with PBRenamer", "Renamer", reg)
        assert called == []
        assert any(line.startswith("warning:") for line in lines)


class TestUninstall:
    def test_removes_everything_of_any_version(self, reg, shortcut_ok):
        dw.install(EXE, "Open with PBRenamer", "Renamer", reg)
        old = rf"{CLASSES}\Applications\pbrenamer-2.5.0-windows-x86_64.exe"
        reg._create(rf"{old}\shell\open\command")
        other = rf"{CLASSES}\Applications\notepad.exe"
        reg._create(other)
        link = dw.shortcut_path()
        assert link.is_file()

        lines = dw.uninstall(reg)

        assert lines
        for parent in ("*", "Directory", r"Directory\Background"):
            assert not reg.has(rf"{CLASSES}\{parent}\shell\PBRenamer")
        assert not reg.has(old)
        assert not reg.has(
            rf"{CLASSES}\Applications\pbrenamer-2.6.0-windows-x86_64.exe"
        )
        assert reg.has(other)
        assert reg.has(rf"{CLASSES}\Directory\shell")  # parents are kept
        assert not link.exists()

    def test_nothing_installed(self, reg):
        assert dw.uninstall(reg) == []


class TestCreateShortcut:
    def test_values_passed_as_environment(self, tmp_path, monkeypatch):
        link = tmp_path / "PBRenamer.lnk"
        seen = {}

        class Result:
            returncode = 0

        def fake_run(args, env, **kwargs):
            seen["args"] = args
            seen["env"] = env
            link.write_text("lnk")
            return Result()

        monkeypatch.setattr(dw.subprocess, "run", fake_run)
        exe = r"C:\My Tools\it's\pbrenamer.exe"
        assert dw._create_shortcut(exe, link, "Renamer") is True
        script = seen["args"][-1]
        assert exe not in script  # never spliced into the script
        assert seen["env"]["PBR_EXE"] == exe
        assert seen["env"]["PBR_LNK"] == str(link)

    def test_powershell_missing(self, tmp_path, monkeypatch):
        def fake_run(*args, **kwargs):
            raise FileNotFoundError("powershell")

        monkeypatch.setattr(dw.subprocess, "run", fake_run)
        assert dw._create_shortcut(EXE, tmp_path / "x.lnk", "d") is False


def test_shortcut_path_without_appdata(monkeypatch):
    monkeypatch.delenv("APPDATA", raising=False)
    assert dw.shortcut_path() is None


def test_shortcut_path_is_a_path(appdata):
    assert isinstance(dw.shortcut_path(), Path)
