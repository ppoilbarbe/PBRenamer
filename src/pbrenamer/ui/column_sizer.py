"""Automatic column widths of a tree, overridden by the user's own widths."""

from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem


class ColumnSizer(QObject):
    """Fit the columns of *tree* to their contents, except the columns the
    user resized by hand: those keep their width until reset().

    QTreeView.resizeColumnToContents() is not used: past
    QHeaderView.resizeContentsPrecision() rows (1000) it skips the last row
    when that row is visible, so a long text there was cut off."""

    def __init__(self, tree: QTreeWidget, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._tree = tree
        self._user_sized: set[int] = set()
        self._pressed = False
        header = tree.header()
        header.sectionResized.connect(self._on_section_resized)
        header.viewport().installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 — Qt override
        if event.type() == QEvent.Type.MouseButtonPress:
            self._pressed = True
        elif event.type() == QEvent.Type.MouseButtonRelease:
            self._pressed = False
        return False

    def _on_section_resized(self, column: int, _old: int, _new: int) -> None:
        """A resize made with the mouse on the header is the user's choice;
        the stretched last section only follows the others."""
        if self._pressed and not self._is_stretched(column):
            self._user_sized.add(column)

    def _is_stretched(self, column: int) -> bool:
        header = self._tree.header()
        if not header.stretchLastSection():
            return False
        for visual in range(header.count() - 1, -1, -1):
            logical = header.logicalIndex(visual)
            if not header.isSectionHidden(logical):
                return logical == column
        return False

    def is_user_sized(self, column: int) -> bool:
        return column in self._user_sized

    def reset(self) -> None:
        """Size every column automatically again."""
        self._user_sized.clear()

    def fit(self, column: int, items: Iterable[QTreeWidgetItem] | None = None) -> None:
        """Set *column* to the width of its widest text among *items*
        (default: every top-level item) and its header."""
        if column in self._user_sized:
            return
        tree = self._tree
        if items is None:
            items = (tree.topLevelItem(i) for i in range(tree.topLevelItemCount()))
        width = tree.header().sectionSizeHint(column)
        for item in items:
            if item.text(column) or not item.icon(column).isNull():
                index = tree.indexFromItem(item, column)
                width = max(width, tree.sizeHintForIndex(index).width())
        tree.setColumnWidth(column, width)

    def set_width(self, column: int, width: int) -> None:
        """Set *column* to *width* pixels, unless the user sized it."""
        if column not in self._user_sized:
            self._tree.setColumnWidth(column, width)

    def widen(self, column: int, width: int) -> None:
        """Make *column* at least *width* pixels wide."""
        if column not in self._user_sized and width > self._tree.columnWidth(column):
            self._tree.setColumnWidth(column, width)
