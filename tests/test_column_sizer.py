"""Tests for the automatic column widths of a tree."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from pbrenamer.ui.column_sizer import ColumnSizer

_LONG = "IMG_20261211_145447_612_a_rather_long_new_name.jpg"


@pytest.fixture
def tree(qtbot):
    widget = QTreeWidget()
    widget.setColumnCount(3)
    widget.setHeaderLabels(["Name", "Preview", "Date"])
    widget.resize(400, 300)
    qtbot.addWidget(widget)
    widget.show()
    return widget


def _fill(tree, n):
    items = [QTreeWidgetItem([f"f{i}", ""]) for i in range(n)]
    tree.addTopLevelItems(items)
    return items


def _text_width(tree, column, item):
    return tree.sizeHintForIndex(tree.indexFromItem(item, column)).width()


def _resize_by_hand(tree, column, width):
    """Resize *column* as a mouse drag on the header does."""
    viewport = tree.header().viewport()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=QPoint(1, 1))
    tree.header().resizeSection(column, width)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=QPoint(1, 1))


def test_fit_measures_the_last_row_past_1000_rows(tree):
    """resizeColumnToContents() skips the visible last row of a long list."""
    items = _fill(tree, 1001)
    items[-1].setText(1, _LONG)
    tree.scrollToBottom()
    ColumnSizer(tree).fit(1)
    assert tree.columnWidth(1) == _text_width(tree, 1, items[-1])


def test_fit_keeps_at_least_the_header_width(tree):
    _fill(tree, 3)
    ColumnSizer(tree).fit(1)
    assert tree.columnWidth(1) == tree.header().sectionSizeHint(1)


def test_fit_narrows_to_the_new_contents(tree):
    items = _fill(tree, 2)
    sizer = ColumnSizer(tree)
    items[0].setText(1, _LONG)
    sizer.fit(1)
    items[0].setText(1, "a.jpg")
    sizer.fit(1)
    assert tree.columnWidth(1) == tree.header().sectionSizeHint(1)


def test_width_set_by_hand_wins_until_reset(tree):
    items = _fill(tree, 2)
    sizer = ColumnSizer(tree)
    _resize_by_hand(tree, 1, 50)
    items[0].setText(1, _LONG)
    sizer.fit(1)
    sizer.widen(1, 500)
    sizer.set_width(1, 500)
    assert sizer.is_user_sized(1)
    assert tree.columnWidth(1) == 50
    sizer.reset()
    sizer.fit(1)
    assert tree.columnWidth(1) == _text_width(tree, 1, items[0])


def test_programmatic_resize_is_not_the_users(tree):
    sizer = ColumnSizer(tree)
    tree.setColumnWidth(1, 50)
    assert not sizer.is_user_sized(1)


def test_stretched_last_section_is_not_the_users(tree):
    """Resizing a column by hand also resizes the stretched last one."""
    sizer = ColumnSizer(tree)
    _resize_by_hand(tree, 0, 60)
    assert sizer.is_user_sized(0)
    assert not sizer.is_user_sized(2)


def test_widen_never_narrows(tree):
    sizer = ColumnSizer(tree)
    tree.setColumnWidth(1, 200)
    sizer.widen(1, 100)
    assert tree.columnWidth(1) == 200
    sizer.widen(1, 250)
    assert tree.columnWidth(1) == 250
