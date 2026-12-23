"""Painting of the Preview column of the file list."""

from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem


class PreviewDelegate(QStyledItemDelegate):
    """Keep the warning icon within :attr:`icon_size` and the height of its
    row, which it never enlarges.

    A view has a single icon size, set to the size of the thumbnails when they
    are shown: without this delegate, the warning icon would take it too."""

    def __init__(self, icon_size: QSize, parent=None) -> None:
        super().__init__(parent)
        self.icon_size = icon_size

    def initStyleOption(self, option, index) -> None:  # noqa: N802
        super().initStyleOption(option, index)
        if not option.icon.isNull():
            row = option.rect.height()
            option.decorationSize = self.icon_size.boundedTo(QSize(row, row))

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        """Width with the icon at its largest, height of the text alone."""
        opt = QStyleOptionViewItem(option)
        super().initStyleOption(opt, index)
        if opt.icon.isNull():
            return super().sizeHint(option, index)
        style = opt.widget.style()
        content = QStyle.ContentsType.CT_ItemViewItem
        opt.decorationSize = self.icon_size
        width = style.sizeFromContents(content, opt, QSize(), opt.widget).width()
        opt.icon = QIcon()
        opt.features &= ~QStyleOptionViewItem.ViewItemFeature.HasDecoration
        height = style.sizeFromContents(content, opt, QSize(), opt.widget).height()
        return QSize(width, height)
