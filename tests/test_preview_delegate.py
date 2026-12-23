"""Tests for the warning icon of the Preview column."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QMainWindow, QStyleOptionViewItem, QTreeWidgetItem

from pbrenamer import settings
from pbrenamer.ui.file_list import FileListController
from pbrenamer.ui.main_window_ui import Ui_MainWindow
from pbrenamer.ui.window_state import WindowState

_THUMB_COLUMN = 2
_TEXT = "a rather long new name.jpg"


def _pixmap(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor("#ff00ff"))
    return pixmap


@pytest.fixture
def make_list(qtbot):
    """Build a shown list of one row with a thumbnail, when *thumb* is not 0,
    then one text row."""
    settings.set_toolbar_icon_size(24)

    def make(thumb: int):
        win = QMainWindow()
        qtbot.addWidget(win)
        ui = Ui_MainWindow()
        ui.setupUi(win)
        ctrl = FileListController(ui, WindowState(), win)
        tree = ui.tblFiles
        tree.setIconSize(QSize(thumb, thumb) if thumb else QSize())
        tree.setColumnHidden(_THUMB_COLUMN, not thumb)
        image = QTreeWidgetItem(["a.jpg", _TEXT])
        if thumb:
            image.setIcon(_THUMB_COLUMN, QIcon(_pixmap(thumb)))
        tree.addTopLevelItems([image, QTreeWidgetItem(["a.xmp", _TEXT])])
        win.show()
        qtbot.waitExposed(win)
        return ctrl, tree

    return make


def _heights(tree) -> list[int]:
    return [tree.visualItemRect(tree.topLevelItem(i)).height() for i in range(2)]


def _painted_size(tree, row: int) -> QSize:
    """Size of the solid warning icon actually painted in *row*."""
    index = tree.indexFromItem(tree.topLevelItem(row), 1)
    rect = tree.visualRect(index)
    image = tree.viewport().grab(rect).toImage()
    color = QColor("#ff00ff")
    found = [
        (x, y)
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y) == color
    ]
    xs, ys = {x for x, _y in found}, {y for _x, y in found}
    return QSize(len(xs), len(ys))


@pytest.mark.parametrize("thumb", [0, 64, 128])
def test_warning_icon_does_not_change_the_row_heights(make_list, qtbot, thumb):
    ctrl, tree = make_list(thumb)
    before = _heights(tree)
    if thumb:
        assert before[0] >= thumb > before[1]
    for item in ctrl.all_items():
        ctrl._mark_conflict(item, "reason")
    qtbot.wait(10)
    assert _heights(tree) == before


@pytest.mark.parametrize("thumb", [0, 64, 128])
def test_warning_icon_size(make_list, qtbot, thumb):
    ctrl, tree = make_list(thumb)
    ctrl._warning_icon = QIcon(_pixmap(256))
    for item in ctrl.all_items():
        ctrl._mark_conflict(item, "reason")
    tree.setColumnWidth(1, 400)
    qtbot.wait(10)
    text_height = _heights(tree)[1]
    assert text_height < 24
    small = QSize(text_height, text_height)
    assert _painted_size(tree, 0) == (QSize(24, 24) if thumb else small)
    assert _painted_size(tree, 1) == small


def test_column_width_leaves_room_for_the_text(make_list):
    ctrl, tree = make_list(64)
    index = tree.indexFromItem(tree.topLevelItem(0), 1)
    without = tree.sizeHintForIndex(index).width()
    ctrl._mark_conflict(tree.topLevelItem(0), "reason")
    assert tree.sizeHintForIndex(index).width() >= without + 24


def test_apply_icon_size_follows_the_settings(make_list):
    ctrl, tree = make_list(64)
    tree.setColumnHidden(4, False)  # the last column is stretched
    ctrl._mark_conflict(tree.topLevelItem(0), "reason")
    ctrl.apply_icon_size()
    width = tree.columnWidth(1)
    settings.set_toolbar_icon_size(32)
    ctrl.apply_icon_size()
    assert tree.columnWidth(1) == width + 8
    option = QStyleOptionViewItem()
    option.rect = QRect(0, 0, 400, 66)
    index = tree.indexFromItem(tree.topLevelItem(0), 1)
    tree.itemDelegateForColumn(1).initStyleOption(option, index)
    assert option.decorationSize == QSize(32, 32)
    assert index.data(Qt.ItemDataRole.ToolTipRole) == "reason"
