#!/usr/bin/env python3
"""Check commit messages for GitHub closing keywords and ``Ticket-done:`` lines.

GitHub closes an issue as soon as a commit whose message holds a closing
keyword (``fixes #12``, ``Closes: owner/repo#12``…) reaches ``main``, whatever
the CI result.  This project closes issues with ``Ticket-done: #12, #15``
lines instead, read by the ``close-issues`` CI job once the whole CI has
passed.  This script rejects:

* a GitHub closing keyword followed by an issue reference;
* a ``Ticket-done`` line that the ``close-issues`` job would misread
  (wrong case or separator, missing ``#``, trailing text…).

A bare ``Fix crash when…`` or a plain ``#12`` reference is accepted: GitHub
only closes an issue for a keyword followed by a reference.

Usage:
    check_commit_msg.py FILE            # commit-msg hook (pre-commit passes
                                        # .git/COMMIT_EDITMSG)
    check_commit_msg.py -               # plain text on stdin (PR description)
    check_commit_msg.py --range A..B    # every commit of a git range (CI)
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys

# The 9 keywords GitHub recognises: close/closes/closed, fix/fixes/fixed,
# resolve/resolves/resolved.  Case ignored, optional colon.
_KEYWORD = r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b"
# What GitHub accepts after the keyword: #12, GH-12, owner/repo#12, or the
# URL of an issue or pull request.
_REFERENCE = (
    r"(?:[\w.-]+/[\w.-]+)?#\d+"
    r"|\bGH-\d+"
    r"|https?://github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/\d+"
)
CLOSING_RE = re.compile(rf"{_KEYWORD}:?\s+(?:{_REFERENCE})", re.IGNORECASE)

# Lines meant as a Ticket-done trailer, well formed or not.
TICKET_LINE_RE = re.compile(r"^\s*ticket[\s_-]*done\b", re.IGNORECASE)
# The only accepted form, the one the close-issues job reads.
TICKET_OK_RE = re.compile(r"^Ticket-done: #\d+(?:, #\d+)*$")

TICKET_SYNTAX = "Ticket-done: #12  or  Ticket-done: #12, #15"
SCISSORS = "------------------------ >8 ------------------------"


def _comment_char() -> str:
    """Return git's comment character (``core.commentChar``, default ``#``)."""
    try:
        value = subprocess.run(
            ["git", "config", "--get", "core.commentChar"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
    except OSError:
        value = ""
    return value if len(value) == 1 else "#"


def strip_message(text: str, comment_char: str = "#") -> list[str]:
    """Return the lines git keeps from an edited message.

    Drops everything from the scissors line (``git commit -v`` appends the
    diff after it) and the comment lines.
    """
    lines = []
    for line in text.splitlines():
        if line.startswith(comment_char) and SCISSORS in line:
            break
        if line.startswith(comment_char):
            continue
        lines.append(line.rstrip())
    return lines


def check_lines(lines: list[str]) -> list[str]:
    """Return the problems found in the message *lines* (empty if none)."""
    problems = []
    for number, line in enumerate(lines, start=1):
        for match in CLOSING_RE.finditer(line):
            problems.append(
                f"line {number}: GitHub closing keyword {match.group(0)!r}: "
                "it closes the issue on push, whatever the CI result; "
                f"use a '{TICKET_SYNTAX}' line instead"
            )
        if TICKET_LINE_RE.match(line) and not TICKET_OK_RE.match(line):
            problems.append(
                f"line {number}: malformed {line.strip()!r}; "
                f"expected '{TICKET_SYNTAX}' at the start of the line"
            )
    return problems


def _check_file(path: str) -> int:
    if path == "-":
        # Plain text (e.g. a pull request description): a "#" line is a
        # Markdown heading, not a comment.
        lines = sys.stdin.read().splitlines()
    else:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = strip_message(fh.read(), _comment_char())
    problems = check_lines(lines)
    for problem in problems:
        print(f"commit message: {problem}", file=sys.stderr)
    return 1 if problems else 0


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=True
    ).stdout


def _check_range(rev_range: str) -> int:
    status = 0
    for sha in _git("rev-list", "--reverse", rev_range).split():
        # %B is the message as stored: comments already removed by git.
        message = _git("log", "-1", "--format=%B", sha)
        subject = message.partition("\n")[0]
        for problem in check_lines(message.splitlines()):
            print(f"{sha[:10]} {subject!r}: {problem}", file=sys.stderr)
            status = 1
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("file", nargs="?", help="commit message file, - for stdin")
    group.add_argument("--range", help="git revision range to check, e.g. A..B")
    args = parser.parse_args(argv)
    if args.range:
        return _check_range(args.range)
    return _check_file(args.file)


if __name__ == "__main__":
    sys.exit(main())
