"""Shell completion: ``--print-completion`` and ``--install-bash-completion``.

The scripts are generated from the argparse parser by ``shtab`` (optional:
``pip install "pbrenamer[completion]"``, always present in the executables
built by PyInstaller). They are static, so pressing Tab never starts
PBRenamer (a one-file executable takes a second or two to start).

A completion is bound to a command name. The script registers it for
``pbrenamer`` and for the name PBRenamer runs under, which holds the version
for the PyInstaller executables (``pbrenamer-2.6.0-linux-x86_64``).

``--install-bash-completion`` writes one file per name into the user
directory of bash-completion (>= 2), which loads it on the first Tab on that
command, with nothing to add to ``~/.bashrc``.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

SHELLS = ("bash", "zsh", "tcsh")

_PROG = "pbrenamer"
# First line of every installed file: only files carrying it are removed.
_MARKER = "# PBRenamer bash completion, written by --install-bash-completion"
_SAFE_NAME = re.compile(r"^[A-Za-z0-9._+-]+$")

# Arguments that take a path, by argparse dest: "file" (a file or a folder)
# or "dir" (a folder only).
_PATH_ARGS = {
    "directory": "file",  # the PATH positional
    "dest": "dir",
    "config_dir": "dir",
}

_MISSING_SHTAB = (
    "error: shell completion needs the 'shtab' package, which is not "
    'installed (pip install "pbrenamer[completion]")'
)


class ShtabMissingError(RuntimeError):
    """``shtab`` is not installed."""


def _shtab():
    try:
        import shtab  # noqa: PLC0415 — optional dependency
    except ImportError as exc:
        raise ShtabMissingError(_MISSING_SHTAB) from exc
    return shtab


def command_names() -> list[str]:
    """Return the command names to complete: ``pbrenamer`` first, then the
    name PBRenamer runs under when it differs (versioned executable)."""
    names = [_PROG]
    if getattr(sys, "frozen", False):
        run_as = sys.executable
    else:
        run_as = sys.argv[0] if sys.argv and not sys.argv[0].endswith(".py") else ""
    name = os.path.basename(run_as)
    if name and name not in names and _SAFE_NAME.match(name):
        names.append(name)
    return names


def _annotate(parser: argparse.ArgumentParser, shtab) -> None:
    kinds = {"file": shtab.FILE, "dir": shtab.DIRECTORY}
    for action in parser._actions:  # noqa: SLF001 — no public accessor
        kind = _PATH_ARGS.get(action.dest)
        if kind is not None:
            action.complete = kinds[kind]  # type: ignore[attr-defined]


def _bind_names(text: str, shell: str, names: list[str]) -> str:
    """Register the completion of *text* (generated for ``pbrenamer``) for
    every command of *names*."""
    extra = names[1:]
    if not extra:
        return text
    if shell == "bash":
        line = re.search(rf"^complete .* {_PROG}$", text, re.MULTILINE)
        if line is None:
            raise RuntimeError("unexpected shtab bash output")
        start, end = line.span()
        return text[:start] + line.group(0) + " " + " ".join(extra) + text[end:]
    if shell == "zsh":
        joined = " ".join(names)
        text = text.replace(f"#compdef {_PROG}\n", f"#compdef {joined}\n", 1)
        return text.replace(f"-N {_PROG}\n", f"-N {joined}\n", 1)
    # tcsh: one `complete` command per name.
    start = text.index(f"complete {_PROG} \\")
    block = text[start:]
    return text + "".join(
        "\n" + block.replace(f"complete {_PROG} \\", f"complete {name} \\", 1)
        for name in extra
    )


def script(
    parser: argparse.ArgumentParser, shell: str, names: list[str] | None = None
) -> str:
    """Return the completion script of *parser* for *shell*, bound to
    *names* (default: `command_names()`).

    Raises ShtabMissingError when ``shtab`` is not installed.
    """
    shtab = _shtab()
    _annotate(parser, shtab)
    text = shtab.complete(parser, shell=shell)
    if not text.endswith("\n"):
        text += "\n"
    return _bind_names(text, shell, names or command_names())


def bash_completion_dir() -> Path:
    """Return the user completion directory of bash-completion."""
    user_dir = os.environ.get("BASH_COMPLETION_USER_DIR", "").split(":")[0]
    if user_dir:
        return Path(user_dir) / "completions"
    data = os.environ.get("XDG_DATA_HOME", "")
    data_home = Path(data) if data and Path(data).is_absolute() else None
    if data_home is None:
        data_home = Path.home() / ".local" / "share"
    return data_home / "bash-completion" / "completions"


def _installed_files(directory: Path) -> list[Path]:
    """Return the files of *directory* that PBRenamer installed."""
    if not directory.is_dir():
        return []
    found = []
    for path in sorted(directory.glob(f"{_PROG}*")):
        try:
            with path.open(encoding="utf-8") as f:
                first = f.readline().rstrip("\n")
        except (OSError, UnicodeDecodeError):
            continue
        if first == _MARKER:
            found.append(path)
    return found


def _unsupported() -> str | None:
    if sys.platform == "win32":
        return (
            "error: bash completion is not supported on Windows "
            "(see --print-completion)"
        )
    return None


def install_bash_completion(parser: argparse.ArgumentParser) -> tuple[bool, str]:
    """Write the bash completion for every command name; remove the files
    of the previous versions. Returns (success, message to print)."""
    error = _unsupported()
    if error:
        return False, error
    names = command_names()
    try:
        text = _MARKER + "\n" + script(parser, "bash", names)
    except ShtabMissingError as exc:
        return False, str(exc)
    directory = bash_completion_dir()
    targets = [directory / name for name in names]
    messages = []
    try:
        directory.mkdir(parents=True, exist_ok=True)
        for stale in _installed_files(directory):
            if stale not in targets:
                stale.unlink()
                messages.append(f"Bash completion removed: {stale}")
        for target in targets:
            target.write_text(text, encoding="utf-8")
            messages.append(f"Bash completion installed: {target}")
    except OSError as exc:
        return False, f"error: {exc}"
    messages.append("It is active in the shells started from now on.")
    return True, "\n".join(messages)


def uninstall_bash_completion() -> tuple[bool, str]:
    """Remove every bash completion file PBRenamer installed, of any version.
    Does not need ``shtab``. Returns (success, message to print)."""
    error = _unsupported()
    if error:
        return False, error
    messages = []
    try:
        for path in _installed_files(bash_completion_dir()):
            path.unlink()
            messages.append(f"Bash completion removed: {path}")
    except OSError as exc:
        return False, f"error: {exc}"
    if not messages:
        return True, "No bash completion found (nothing to remove)."
    return True, "\n".join(messages)
