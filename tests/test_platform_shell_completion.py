"""Tests for pbrenamer.platform.shell_completion."""

from __future__ import annotations

import shutil
import subprocess
import sys

import pytest

from pbrenamer.__main__ import _build_parser, main
from pbrenamer.platform import shell_completion as sc

EXE_NAME = "pbrenamer-2.6.0-linux-x86_64"
NAMES = ["pbrenamer", EXE_NAME]


@pytest.fixture
def no_shtab(monkeypatch):
    """Make ``import shtab`` fail, as when the package is not installed."""
    monkeypatch.setitem(sys.modules, "shtab", None)


@pytest.fixture
def completion_dir(tmp_path, monkeypatch):
    monkeypatch.delenv("BASH_COMPLETION_USER_DIR", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr(sys, "platform", "linux")
    return tmp_path / "bash-completion" / "completions"


@pytest.fixture
def frozen(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", f"/opt/bin/{EXE_NAME}")


def _run_main(monkeypatch, *args: str) -> int:
    monkeypatch.setattr(sys, "argv", ["pbrenamer", *args])
    with pytest.raises(SystemExit) as exc:
        main()
    return exc.value.code


class TestCommandNames:
    def test_frozen_executable_adds_its_name(self, frozen):
        assert sc.command_names() == NAMES

    def test_installed_script(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["/home/u/.local/bin/pbrenamer"])
        assert sc.command_names() == ["pbrenamer"]

    def test_python_m(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["/src/pbrenamer/__main__.py"])
        assert sc.command_names() == ["pbrenamer"]

    def test_unsafe_name_ignored(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["/bin/pb renamer"])
        assert sc.command_names() == ["pbrenamer"]


class TestScript:
    def test_bash_bound_to_every_name(self):
        text = sc.script(_build_parser(), "bash", NAMES)
        assert text.endswith(f"-F _shtab_pbrenamer pbrenamer {EXE_NAME}\n")

    @pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
    def test_bash_syntax(self, tmp_path):
        path = tmp_path / "pbrenamer"
        path.write_text(sc.script(_build_parser(), "bash", NAMES))
        subprocess.run(["bash", "-n", str(path)], check=True)

    def test_bash_paths_and_choices(self):
        text = sc.script(_build_parser(), "bash", ["pbrenamer"])
        assert "_shtab_pbrenamer_pos_0_COMPGEN=_shtab_compgen_files" in text
        assert "_shtab_pbrenamer___dest_COMPGEN=_shtab_compgen_dirs" in text
        assert "_shtab_pbrenamer___config_dir_COMPGEN=_shtab_compgen_dirs" in text
        assert "_shtab_pbrenamer___case_choices=(none upper lower" in text

    def test_zsh_bound_to_every_name(self):
        text = sc.script(_build_parser(), "zsh", NAMES)
        assert text.startswith(f"#compdef pbrenamer {EXE_NAME}\n")
        assert f"compdef _shtab_pbrenamer -N pbrenamer {EXE_NAME}\n" in text

    def test_tcsh_one_complete_per_name(self):
        text = sc.script(_build_parser(), "tcsh", NAMES)
        assert "complete pbrenamer \\" in text
        assert f"complete {EXE_NAME} \\" in text

    def test_single_name_unchanged(self):
        text = sc.script(_build_parser(), "zsh", ["pbrenamer"])
        assert text.startswith("#compdef pbrenamer\n")

    def test_shtab_missing(self, no_shtab):
        with pytest.raises(sc.ShtabMissingError, match="shtab"):
            sc.script(_build_parser(), "bash")


class TestInstall:
    def test_one_file_per_name(self, completion_dir, frozen):
        ok, message = sc.install_bash_completion(_build_parser())
        assert ok
        for name in NAMES:
            path = completion_dir / name
            lines = path.read_text().splitlines()
            assert lines[0] == sc._MARKER
            assert lines[-1].endswith(f"pbrenamer {EXE_NAME}")
            assert f"Bash completion installed: {path}" in message

    def test_previous_versions_removed(self, completion_dir, frozen):
        completion_dir.mkdir(parents=True)
        old = completion_dir / "pbrenamer-2.5.0-linux-x86_64"
        old.write_text(sc._MARKER + "\nold\n")
        foreign = completion_dir / "pbrenamer-tools"  # not written by us
        foreign.write_text("complete -F _x pbrenamer-tools\n")
        ok, message = sc.install_bash_completion(_build_parser())
        assert ok
        assert not old.exists()
        assert foreign.exists()
        assert f"Bash completion removed: {old}" in message

    def test_user_dir_variable(self, tmp_path, monkeypatch):
        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setenv("BASH_COMPLETION_USER_DIR", f"{tmp_path}/a:{tmp_path}/b")
        assert sc.bash_completion_dir() == tmp_path / "a" / "completions"

    def test_default_dir(self, tmp_path, monkeypatch):
        monkeypatch.delenv("BASH_COMPLETION_USER_DIR", raising=False)
        monkeypatch.delenv("XDG_DATA_HOME", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path))
        expected = tmp_path / ".local" / "share" / "bash-completion" / "completions"
        assert sc.bash_completion_dir() == expected

    def test_shtab_missing(self, completion_dir, no_shtab):
        ok, message = sc.install_bash_completion(_build_parser())
        assert not ok
        assert "shtab" in message
        assert not completion_dir.exists()

    def test_windows_refused(self, monkeypatch):
        monkeypatch.setattr(sys, "platform", "win32")
        ok, message = sc.install_bash_completion(_build_parser())
        assert not ok
        assert "Windows" in message


class TestUninstall:
    def test_removes_every_version(self, completion_dir, frozen):
        sc.install_bash_completion(_build_parser())
        old = completion_dir / "pbrenamer-2.5.0-linux-x86_64"
        old.write_text(sc._MARKER + "\n")
        ok, message = sc.uninstall_bash_completion()
        assert ok
        assert not list(completion_dir.iterdir())
        assert message.count("Bash completion removed") == 3

    def test_nothing_installed(self, completion_dir):
        assert sc.uninstall_bash_completion() == (
            True,
            "No bash completion found (nothing to remove).",
        )

    def test_works_without_shtab(self, completion_dir, no_shtab):
        completion_dir.mkdir(parents=True)
        (completion_dir / "pbrenamer").write_text(sc._MARKER + "\n")
        ok, _message = sc.uninstall_bash_completion()
        assert ok
        assert not (completion_dir / "pbrenamer").exists()


class TestCommandLine:
    def test_print_completion(self, monkeypatch, capsys):
        assert _run_main(monkeypatch, "--print-completion", "zsh") == 0
        assert capsys.readouterr().out.startswith("#compdef pbrenamer")

    def test_print_completion_without_shtab(self, monkeypatch, capsys, no_shtab):
        assert _run_main(monkeypatch, "--print-completion", "bash") == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert 'pip install "pbrenamer[completion]"' in captured.err

    def test_install_and_uninstall(self, monkeypatch, capsys, completion_dir):
        assert _run_main(monkeypatch, "--install-bash-completion") == 0
        assert (completion_dir / "pbrenamer").is_file()
        assert _run_main(monkeypatch, "--uninstall-bash-completion") == 0
        assert not (completion_dir / "pbrenamer").exists()
        assert "Bash completion removed" in capsys.readouterr().out

    def test_install_without_shtab(self, monkeypatch, capsys, completion_dir, no_shtab):
        assert _run_main(monkeypatch, "--install-bash-completion") == 1
        assert "shtab" in capsys.readouterr().err

    def test_options_exclusive(self, monkeypatch):
        assert (
            _run_main(
                monkeypatch, "--install-bash-completion", "--uninstall-bash-completion"
            )
            == 2
        )
