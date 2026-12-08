"""Tests for tools/check_commit_msg.py (commit-msg hook and CI check)."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[1] / "tools" / "check_commit_msg.py"
_spec = importlib.util.spec_from_file_location("check_commit_msg", _PATH)
ccm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ccm)


@pytest.mark.parametrize(
    "line",
    [
        "Fixes #12",
        "fix #12",
        "FIXED: #12",
        "Closes #3, closes #4",
        "This resolves owner/repo#7",
        "Resolved GH-8",
        "close https://github.com/owner/repo/issues/9",
        "Fix crash (fixes #10)",
    ],
)
def test_closing_keyword_rejected(line):
    problems = ccm.check_lines(["Subject", "", line])
    assert problems and "closing keyword" in problems[0]


@pytest.mark.parametrize(
    "line",
    [
        "Fix crash when the folder is empty",
        "Fixed typo in the user guide",
        "Bugfix #12",  # keyword inside a word
        "Prefixes #3 are kept",
        "See #12",
        "Refs #12 and #13",
        "Conversion tables for replacement fields (#21)",
    ],
)
def test_ordinary_text_accepted(line):
    assert ccm.check_lines([line]) == []


@pytest.mark.parametrize("line", ["Ticket-done: #12", "Ticket-done: #12, #15, #3"])
def test_ticket_done_accepted(line):
    assert ccm.check_lines(["Subject", "", line]) == []


@pytest.mark.parametrize(
    "line",
    [
        "ticket-done: #12",
        "Ticket-Done: #12",
        "Ticket done: #12",
        "Ticket_done: #12",
        "Ticket-done #12",
        "Ticket-done: 12",
        "Ticket-done: #12 #15",
        "Ticket-done: #12,#15",
        "Ticket-done: #12 (partly)",
        "  Ticket-done: #12",
        "Ticket-done:",
    ],
)
def test_ticket_done_malformed(line):
    problems = ccm.check_lines([line])
    assert len(problems) == 1 and "malformed" in problems[0]


def test_strip_message_drops_comments_and_diff():
    text = (
        "Subject\n"
        "\n"
        "# Please enter the commit message. Fixes #1\n"
        "# ------------------------ >8 ------------------------\n"
        "+ fixes #2 in the diff\n"
    )
    lines = ccm.strip_message(text)
    assert lines == ["Subject", ""]
    assert ccm.check_lines(lines) == []


def test_main_file(tmp_path, capsys):
    msg = tmp_path / "COMMIT_EDITMSG"
    msg.write_text("Subject\n\nTicket-done: #4\n", encoding="utf-8")
    assert ccm.main([str(msg)]) == 0
    msg.write_text("Subject\n\nCloses #4\n", encoding="utf-8")
    assert ccm.main([str(msg)]) == 1
    assert "Ticket-done" in capsys.readouterr().err


def test_main_stdin_keeps_markdown_headings(monkeypatch):
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO("Title\n\n# Fixes #5\n"))
    assert ccm.main(["-"]) == 1


def test_main_range(tmp_path, monkeypatch, capsys):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")
    git("commit", "-q", "--allow-empty", "-m", "Base")
    git("commit", "-q", "--allow-empty", "-m", "Good\n\nTicket-done: #1")
    git("commit", "-q", "--allow-empty", "-m", "Bad\n\nfixes #2")
    monkeypatch.chdir(tmp_path)
    assert ccm.main(["--range", "HEAD~2..HEAD"]) == 1
    err = capsys.readouterr().err
    assert "'Bad'" in err and "'Good'" not in err
    assert ccm.main(["--range", "HEAD~2..HEAD~1"]) == 0
