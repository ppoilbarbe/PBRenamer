"""Tests for SelectionMemory — selections remembered per folder."""

from __future__ import annotations

import os

from pbrenamer.ui.selection_memory import SelectionMemory


def _p(*parts: str) -> str:
    return os.path.join(os.sep, "data", *parts)


class TestSelectionMemory:
    def test_store_and_recall(self):
        memory = SelectionMemory()
        memory.store(_p("one"), {_p("one", "a"), _p("one", "b")}, _p("one", "b"))
        listed = [_p("one", n) for n in "abc"]
        assert memory.recall(_p("one"), listed) == (
            {_p("one", "a"), _p("one", "b")},
            _p("one", "b"),
        )
        assert len(memory) == 1

    def test_unknown_folder(self):
        assert SelectionMemory().recall(_p("one"), [_p("one", "a")]) == (set(), None)

    def test_folder_written_otherwise(self):
        memory = SelectionMemory()
        memory.store(_p("one"), {_p("one", "a")}, None)
        other = os.path.join(_p("two"), os.pardir, "one")
        assert memory.recall(other, [_p("one", "a")]) == ({_p("one", "a")}, None)

    def test_limited_to_listed(self):
        memory = SelectionMemory()
        memory.store(_p("one"), {_p("one", "a"), _p("one", "b")}, _p("one", "a"))
        assert memory.recall(_p("one"), [_p("one", "b")]) == ({_p("one", "b")}, None)
        assert memory.recall(_p("one"), [_p("one", "c")]) == (set(), None)

    def test_empty_selection_drops_entry(self):
        memory = SelectionMemory()
        memory.store(_p("one"), {_p("one", "a")}, None)
        memory.store(_p("one"), set(), _p("one", "a"))
        assert len(memory) == 0

    def test_clear(self):
        memory = SelectionMemory()
        memory.store(_p("one"), {_p("one", "a")}, None)
        memory.store(_p("two"), {_p("two", "a")}, None)
        memory.clear()
        assert len(memory) == 0
