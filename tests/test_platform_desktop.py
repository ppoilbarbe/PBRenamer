"""Tests for pbrenamer.platform.desktop — user-level .desktop entry install."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pbrenamer.platform import desktop
from pbrenamer.platform.desktop import (
    _resolve_executable,
    _xdg_data_home,
    install_desktop_entry,
    uninstall_desktop_entry,
)


class TestResolveExecutable:
    def test_returns_resolved_script_path(self, tmp_path, monkeypatch):
        script = tmp_path / "pbrenamer"
        script.touch()
        monkeypatch.setattr(sys, "argv", [str(script)])
        assert _resolve_executable() == str(script.resolve())

    def test_falls_back_to_path_lookup_for_module_invocation(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["/some/path/__main__.py"])
        with patch("shutil.which", return_value="/usr/bin/pbrenamer"):
            assert _resolve_executable() == "/usr/bin/pbrenamer"

    def test_returns_none_when_unresolvable(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["/some/path/__main__.py"])
        with patch("shutil.which", return_value=None):
            assert _resolve_executable() is None

    def test_frozen_executable(self, monkeypatch):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", r"C:\Tools\pbrenamer.exe")
        assert _resolve_executable() == r"C:\Tools\pbrenamer.exe"

    def test_missing_argv0_file_falls_back_to_path_lookup(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["/nonexistent/pbrenamer"])
        with patch("shutil.which", return_value="/usr/bin/pbrenamer"):
            assert _resolve_executable() == "/usr/bin/pbrenamer"


class TestXdgDataHome:
    def test_default(self, tmp_path, monkeypatch):
        monkeypatch.delenv("XDG_DATA_HOME", raising=False)
        with patch.object(Path, "home", return_value=tmp_path):
            assert _xdg_data_home() == tmp_path / ".local" / "share"

    def test_custom(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
        assert _xdg_data_home() == tmp_path

    def test_relative_ignored(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XDG_DATA_HOME", "relative/path")
        with patch.object(Path, "home", return_value=tmp_path):
            assert _xdg_data_home() == tmp_path / ".local" / "share"


class TestLocalizedComments:
    def test_no_catalogues_returns_default_only(self, tmp_path, monkeypatch):
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)
        assert desktop._localized_comments() == [f"Comment={desktop._DESCRIPTION}"]

    def test_translated_language_gets_localized_line(self, tmp_path, monkeypatch):
        mo_dir = tmp_path / "fr" / "LC_MESSAGES"
        mo_dir.mkdir(parents=True)
        (mo_dir / "pbrenamer.mo").touch()
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)

        fake_translation = MagicMock()
        fake_translation.gettext.return_value = "Un utilitaire de renommage."
        with patch("gettext.translation", return_value=fake_translation):
            lines = desktop._localized_comments()

        assert lines == [
            f"Comment={desktop._DESCRIPTION}",
            "Comment[fr]=Un utilitaire de renommage.",
        ]

    def test_untranslated_language_is_skipped(self, tmp_path, monkeypatch):
        mo_dir = tmp_path / "en" / "LC_MESSAGES"
        mo_dir.mkdir(parents=True)
        (mo_dir / "pbrenamer.mo").touch()
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)

        fake_translation = MagicMock()
        fake_translation.gettext.return_value = desktop._DESCRIPTION
        with patch("gettext.translation", return_value=fake_translation):
            lines = desktop._localized_comments()

        assert lines == [f"Comment={desktop._DESCRIPTION}"]

    def test_missing_catalogue_is_skipped(self, tmp_path, monkeypatch):
        mo_dir = tmp_path / "de" / "LC_MESSAGES"
        mo_dir.mkdir(parents=True)
        (mo_dir / "pbrenamer.mo").touch()
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)

        with patch("gettext.translation", side_effect=FileNotFoundError):
            lines = desktop._localized_comments()

        assert lines == [f"Comment={desktop._DESCRIPTION}"]


class TestDesktopEntryContent:
    def test_name_is_never_localized(self, tmp_path, monkeypatch):
        mo_dir = tmp_path / "fr" / "LC_MESSAGES"
        mo_dir.mkdir(parents=True)
        (mo_dir / "pbrenamer.mo").touch()
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)

        fake_translation = MagicMock()
        fake_translation.gettext.return_value = "Traduit"
        with patch("gettext.translation", return_value=fake_translation):
            content = desktop._desktop_entry_content("/usr/bin/pbrenamer")

        assert "Name=PBRenamer" in content
        assert "Name[fr]" not in content
        assert "Comment[fr]=Traduit" in content

    def test_includes_exec_and_default_comment(self, tmp_path, monkeypatch):
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)
        content = desktop._desktop_entry_content("/usr/bin/pbrenamer")
        assert "Exec=/usr/bin/pbrenamer %f" in content
        assert f"Comment={desktop._DESCRIPTION}" in content

    def test_declares_directory_and_file_mime_types(self, tmp_path, monkeypatch):
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)
        content = desktop._desktop_entry_content("/usr/bin/pbrenamer")
        assert "MimeType=inode/directory;application/octet-stream;" in content


class TestNemoActionContent:
    def test_opens_single_selection_with_pbrenamer(self, tmp_path, monkeypatch):
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)
        content = desktop._nemo_action_content("/usr/bin/pbrenamer")
        assert content.startswith("[Nemo Action]\n")
        assert "Name=Open with PBRenamer" in content
        assert "Exec=/usr/bin/pbrenamer %F" in content
        assert "Quote=double" in content
        assert "Selection=s" in content
        assert "Extensions=any;" in content

    def test_name_is_localized(self, tmp_path, monkeypatch):
        mo_dir = tmp_path / "fr" / "LC_MESSAGES"
        mo_dir.mkdir(parents=True)
        (mo_dir / "pbrenamer.mo").touch()
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)

        fake_translation = MagicMock()
        fake_translation.gettext.side_effect = lambda s: (
            "Ouvrir avec {app}" if s == desktop._OPEN_WITH else s
        )
        with patch("gettext.translation", return_value=fake_translation):
            content = desktop._nemo_action_content("/usr/bin/pbrenamer")

        assert "Name[fr]=Ouvrir avec PBRenamer" in content

    def test_exec_path_with_spaces_is_quoted(self, tmp_path, monkeypatch):
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)
        content = desktop._nemo_action_content("/opt/my apps/pbrenamer")
        assert "Exec='/opt/my apps/pbrenamer' %F" in content


class TestDesktopExecArg:
    def test_plain_path_is_left_unquoted(self):
        assert desktop._desktop_exec_arg("/usr/bin/pbrenamer") == "/usr/bin/pbrenamer"

    def test_path_with_spaces_is_quoted(self):
        assert (
            desktop._desktop_exec_arg("/opt/my apps/pbrenamer")
            == '"/opt/my apps/pbrenamer"'
        )

    def test_reserved_characters_are_escaped(self):
        # Exec level: \" \` \$ \\ ; the key file doubles every backslash.
        assert (
            desktop._desktop_exec_arg('/a"b`c$d\\e')
            == '"/a\\\\"b\\\\`c\\\\$d\\\\\\\\e"'
        )


class TestDolphinServiceMenuContent:
    def test_top_level_single_selection_action(self, tmp_path, monkeypatch):
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)
        content = desktop._dolphin_service_menu_content("/usr/bin/pbrenamer")
        assert content.startswith("[Desktop Entry]\nType=Service\n")
        assert "MimeType=all/all;" in content
        assert "X-KDE-ServiceTypes=KonqPopupMenu/Plugin" in content
        assert "X-KDE-Priority=TopLevel" in content
        assert "Actions=openWithPBRenamer;" in content
        action = content.split("[Desktop Action openWithPBRenamer]\n", 1)[1]
        assert "Name=Open with PBRenamer" in action
        assert "Exec=/usr/bin/pbrenamer %f" in action


class TestFileManagerActionContent:
    def test_single_selection_action(self, tmp_path, monkeypatch):
        monkeypatch.setattr(desktop, "_LOCALE_DIR", tmp_path)
        content = desktop._file_manager_action_content("/usr/bin/pbrenamer")
        assert content.startswith("[Desktop Entry]\nType=Action\n")
        assert "Name=Open with PBRenamer" in content
        assert f"Tooltip={desktop._DESCRIPTION}" in content
        assert "Profiles=default;" in content
        profile = content.split("[X-Action-Profile default]\n", 1)[1]
        assert "Exec=/usr/bin/pbrenamer %f" in profile
        assert "MimeTypes=all/all;" in profile
        assert "SelectionCount==1" in profile


class TestInstallDesktopEntry:
    def test_macos_has_nothing_to_install(self):
        with patch.object(sys, "platform", "darwin"):
            ok, message = install_desktop_entry()
        assert ok is False
        assert "nothing to install on macOS" in message
        assert "installer" not in message

    def test_other_platform_rejected(self):
        with patch.object(sys, "platform", "sunos5"):
            ok, message = install_desktop_entry()
        assert ok is False
        assert "not supported on sunos5" in message

    def test_windows_uses_the_registry(self, monkeypatch):
        from pbrenamer.platform import _desktop_windows

        calls = []
        monkeypatch.setattr(
            _desktop_windows,
            "install",
            lambda exe, label, description: calls.append((exe, label)) or ["done"],
        )
        monkeypatch.setattr(desktop, "_resolve_executable", lambda: r"C:\p.exe")
        monkeypatch.setattr(desktop, "_ui_gettext", lambda: lambda msgid: msgid)
        with patch.object(sys, "platform", "win32"):
            ok, message = install_desktop_entry()
        assert ok is True
        assert message == "done"
        assert calls == [(r"C:\p.exe", "Open with PBRenamer")]

    def test_windows_label_is_translated(self, monkeypatch):
        from pbrenamer.platform import _desktop_windows

        labels = []
        monkeypatch.setattr(
            _desktop_windows,
            "install",
            lambda exe, label, description: labels.append(label) or [],
        )
        monkeypatch.setattr(desktop, "_resolve_executable", lambda: r"C:\p.exe")
        monkeypatch.setattr(
            desktop,
            "_ui_gettext",
            lambda: (
                lambda msgid: (
                    "Ouvrir avec {app}" if msgid == desktop._OPEN_WITH else msgid
                )
            ),
        )
        with patch.object(sys, "platform", "win32"):
            install_desktop_entry()
        assert labels == ["Ouvrir avec PBRenamer"]

    def test_windows_registry_error(self, monkeypatch):
        from pbrenamer.platform import _desktop_windows

        def fail(*args):
            raise PermissionError("denied")

        monkeypatch.setattr(_desktop_windows, "install", fail)
        monkeypatch.setattr(desktop, "_resolve_executable", lambda: r"C:\p.exe")
        monkeypatch.setattr(desktop, "_ui_gettext", lambda: lambda msgid: msgid)
        with patch.object(sys, "platform", "win32"):
            ok, message = install_desktop_entry()
        assert ok is False
        assert "registry update failed" in message

    def test_no_executable_found(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["/some/path/__main__.py"])
        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", return_value=None):
                ok, message = install_desktop_entry()
        assert ok is False
        assert "could not locate" in message

    def test_success_writes_desktop_file_and_icon(self, tmp_path, monkeypatch):
        script = tmp_path / "bin" / "pbrenamer"
        script.parent.mkdir()
        script.touch()
        monkeypatch.setattr(sys, "argv", [str(script)])
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))

        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", return_value=None):  # no update-* tools
                ok, message = install_desktop_entry()

        assert ok is True
        desktop_path = tmp_path / "share" / "applications" / "pbrenamer.desktop"
        icon_path = (
            tmp_path
            / "share"
            / "icons"
            / "hicolor"
            / "scalable"
            / "apps"
            / "pbrenamer.svg"
        )
        assert str(desktop_path) in message
        assert desktop_path.is_file()
        assert icon_path.is_file()

        content = desktop_path.read_text(encoding="utf-8")
        assert "[Desktop Entry]" in content
        assert "Name=PBRenamer" in content
        assert f"Exec={script.resolve()} %f" in content
        assert "Icon=pbrenamer" in content

    @pytest.mark.parametrize(
        ("rel_path", "label", "exec_line"),
        [
            (
                ("nemo", "actions", "pbrenamer.nemo_action"),
                "Nemo action",
                "Exec={exe} %F",
            ),
            (
                ("kio", "servicemenus", "pbrenamer.desktop"),
                "Dolphin service menu",
                "Exec={exe} %f",
            ),
            (
                ("file-manager", "actions", "pbrenamer.desktop"),
                "Caja / PCManFM action",
                "Exec={exe} %f",
            ),
        ],
    )
    def test_file_manager_actions_always_installed(
        self, tmp_path, monkeypatch, rel_path, label, exec_line
    ):
        # No file manager on PATH and no data dir: the home may be shared with
        # machines that run another file manager, so every action is written.
        script = tmp_path / "bin" / "pbrenamer"
        script.parent.mkdir()
        script.touch()
        monkeypatch.setattr(sys, "argv", [str(script)])
        share = tmp_path / "share"
        monkeypatch.setenv("XDG_DATA_HOME", str(share))

        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", return_value=None):
                ok, message = install_desktop_entry()

        assert ok is True
        action = share.joinpath(*rel_path)
        assert action.is_file()
        assert f"{label} installed: {action}" in message
        content = action.read_text(encoding="utf-8")
        assert exec_line.format(exe=script.resolve()) in content

    def test_dolphin_service_menu_is_executable(self, tmp_path, monkeypatch):
        script = tmp_path / "bin" / "pbrenamer"
        script.parent.mkdir()
        script.touch()
        monkeypatch.setattr(sys, "argv", [str(script)])
        share = tmp_path / "share"
        monkeypatch.setenv("XDG_DATA_HOME", str(share))

        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", return_value=None):
                ok, _message = install_desktop_entry()

        assert ok is True
        service_menu = share / "kio" / "servicemenus" / "pbrenamer.desktop"
        assert service_menu.stat().st_mode & 0o111

    def test_success_invokes_available_update_tools(self, tmp_path, monkeypatch):
        script = tmp_path / "bin" / "pbrenamer"
        script.parent.mkdir()
        script.touch()
        monkeypatch.setattr(sys, "argv", [str(script)])
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))

        calls = []
        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", side_effect=lambda cmd: f"/usr/bin/{cmd}"):
                with patch(
                    "subprocess.run",
                    side_effect=lambda args, **kw: calls.append(args),
                ):
                    ok, _message = install_desktop_entry()

        assert ok is True
        invoked = [c[0] for c in calls]
        assert "/usr/bin/update-desktop-database" in invoked
        assert "/usr/bin/gtk-update-icon-cache" in invoked


class TestUninstallDesktopEntry:
    def test_macos_has_nothing_to_remove(self):
        with patch.object(sys, "platform", "darwin"):
            ok, message = uninstall_desktop_entry()
        assert ok is False
        assert "nothing to install on macOS" in message

    @pytest.mark.parametrize(
        ("lines", "expected"), [(["removed"], "removed"), ([], "nothing to remove")]
    )
    def test_windows_uses_the_registry(self, monkeypatch, lines, expected):
        from pbrenamer.platform import _desktop_windows

        monkeypatch.setattr(_desktop_windows, "uninstall", lambda: lines)
        with patch.object(sys, "platform", "win32"):
            ok, message = uninstall_desktop_entry()
        assert ok is True
        assert expected in message

    def test_nothing_to_remove_is_not_an_error(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", return_value=None):
                ok, message = uninstall_desktop_entry()
        assert ok is True
        assert "nothing to remove" in message

    def test_removes_existing_entry_and_icon(self, tmp_path, monkeypatch):
        script = tmp_path / "bin" / "pbrenamer"
        script.parent.mkdir()
        script.touch()
        monkeypatch.setattr(sys, "argv", [str(script)])
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))

        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", return_value=None):
                install_ok, _msg = install_desktop_entry()
                assert install_ok is True

                desktop_path = tmp_path / "share" / "applications" / "pbrenamer.desktop"
                icon_path = (
                    tmp_path
                    / "share"
                    / "icons"
                    / "hicolor"
                    / "scalable"
                    / "apps"
                    / "pbrenamer.svg"
                )
                assert desktop_path.is_file()
                assert icon_path.is_file()

                ok, message = uninstall_desktop_entry()

        assert ok is True
        assert str(desktop_path) in message
        assert not desktop_path.exists()
        assert not icon_path.exists()

    def test_removes_file_manager_actions(self, tmp_path, monkeypatch):
        share = tmp_path / "share"
        monkeypatch.setenv("XDG_DATA_HOME", str(share))
        actions = [
            share / "nemo" / "actions" / "pbrenamer.nemo_action",
            share / "kio" / "servicemenus" / "pbrenamer.desktop",
            share / "file-manager" / "actions" / "pbrenamer.desktop",
        ]
        for action in actions:
            action.parent.mkdir(parents=True)
            action.write_text("[Desktop Entry]\n", encoding="utf-8")

        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", return_value=None):
                ok, _message = uninstall_desktop_entry()

        assert ok is True
        for action in actions:
            assert not action.exists()

    def test_invokes_available_update_tools(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))

        calls = []
        with patch.object(sys, "platform", "linux"):
            with patch("shutil.which", side_effect=lambda cmd: f"/usr/bin/{cmd}"):
                with patch(
                    "subprocess.run",
                    side_effect=lambda args, **kw: calls.append(args),
                ):
                    ok, _message = uninstall_desktop_entry()

        assert ok is True
        invoked = [c[0] for c in calls]
        assert "/usr/bin/update-desktop-database" in invoked
        assert "/usr/bin/gtk-update-icon-cache" in invoked
