"""Custom reusable widgets."""

from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QObject, QPointF, QRect, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFontDatabase,
    QIcon,
    QKeySequence,
    QPainter,
    QTextLayout,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QCompleter,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QRadioButton,
    QStyle,
    QStyleOptionFrame,
    QToolBar,
    QToolButton,
    QToolTip,
    QWidget,
)

from pbrenamer import settings
from pbrenamer.resources import path as _resource

ERROR_LABEL_STYLE = "QLabel { color: #cc0000; }"
_WARNING_ICON_SIZE = 24


class WarningBanner(QWidget):
    """Hidden by default: *text*, wrapped, beside the warning icon; in red
    with *error*."""

    def __init__(self, text: str, parent=None, *, error: bool = False) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 4, 4, 4)
        icon = QLabel(self)
        icon.setPixmap(
            QIcon(_resource("warning.svg")).pixmap(
                _WARNING_ICON_SIZE, _WARNING_ICON_SIZE
            )
        )
        icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        row.addWidget(icon)
        self.label = QLabel(text, self)
        self.label.setWordWrap(True)
        if error:
            self.label.setStyleSheet(ERROR_LABEL_STYLE)
        row.addWidget(self.label, 1)
        self.setVisible(False)


def disable_inline_completion(combo: QComboBox) -> None:
    """Offer the history matches of an editable *combo* in a popup instead of
    completing inline.

    The default inline completion appends the rest of the first history entry
    that starts with the typed text (ignoring case): what is shown, and what
    the Enter key validates, is then that entry instead of the typed text.
    ``setLineEdit()`` installs a new completer: call this after it.
    """
    completer = combo.completer()
    completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    completer.setCaseSensitivity(Qt.CaseSensitivity.CaseSensitive)


def toolbar_icon_size(widget: QWidget) -> QSize:
    """Icon size of the toolbar buttons of *widget*: the one chosen in the
    settings or, for *System*, the toolbar icon size of the style and
    platform theme."""
    size = settings.get_toolbar_icon_size()
    if not size:
        size = widget.style().pixelMetric(
            QStyle.PixelMetric.PM_ToolBarIconSize, None, widget
        )
    return QSize(size, size)


def button_icon_size(widget: QWidget) -> QSize:
    """Icon size of the buttons and tool buttons of *widget*: the one chosen
    in the settings or, for *System*, the button icon size of the style."""
    size = settings.get_button_icon_size()
    if not size:
        size = widget.style().pixelMetric(
            QStyle.PixelMetric.PM_ButtonIconSize, None, widget
        )
    return QSize(size, size)


def apply_button_icon_size(window: QWidget) -> None:
    """Give the button icon size to the push and tool buttons of *window*
    (check boxes, radio buttons and the buttons of its separate windows,
    such as the image viewer toolbar, are left alone, and so are the
    buttons of the window's toolbars, which follow the toolbar icon size)."""
    size = button_icon_size(window)
    for button in window.findChildren(QAbstractButton):
        if isinstance(button, (QCheckBox, QRadioButton)) or _is_toolbar_action(button):
            continue
        if button.window() is window:
            button.setIconSize(size)


def _is_toolbar_action(button: QAbstractButton) -> bool:
    """True for the button a toolbar shows for one of its actions."""
    return (
        isinstance(button, QToolButton)
        and button.defaultAction() is not None
        and isinstance(button.parentWidget(), QToolBar)
    )


def apply_toolbar_icon_size(*bars: QToolBar) -> None:
    """Give the toolbar icon size of the settings to *bars*."""
    for bar in bars:
        bar.setIconSize(toolbar_icon_size(bar))


def action_tooltip(action) -> str:
    """Name of *action* followed by its shortcut, if any."""
    name = action.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
    keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
    if not keys:
        return name
    return _("{action} ({shortcut})").format(action=name, shortcut=keys)


class _ActionTooltips(QObject):
    """Event filter giving the buttons of a toolbar the tooltip of
    :func:`action_tooltip` instead of the action's own tooltip, which the
    menus and the image viewer keep."""

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.ToolTip and isinstance(obj, QToolButton):
            action = obj.defaultAction()
            if action is not None:
                QToolTip.showText(event.globalPos(), action_tooltip(action), obj)
                return True
        return False


def name_and_shortcut_tooltips(bar: QToolBar) -> None:
    """Show the name and shortcut of its action as the tooltip of each
    button of *bar*."""
    tooltips = _ActionTooltips(bar)
    for action in bar.actions():
        button = bar.widgetForAction(action)
        if isinstance(button, QToolButton):
            button.installEventFilter(tooltips)


class WhitespaceLineEdit(QLineEdit):
    """Fixed-pitch QLineEdit that renders spaces as a grey dot and tabs as → (blue)."""

    _TAB_MARKER = "→"  # RIGHTWARDS ARROW
    _SPACE_COLOR = QColor(160, 160, 160)
    _TAB_COLOR = QColor(80, 140, 200)
    _DOT_RADIUS = 1.5  # px

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        text = self.text()
        if not text:
            return
        ws = [(i, ch) for i, ch in enumerate(text) if ch in (" ", "\t")]
        if not ws:
            return

        # QTextLayout uses the same shaping engine as QLineEdit internally.
        # cursorToX(i) is computed in floating-point, avoiding the accumulated
        # rounding errors of summing horizontalAdvance() char-by-char.
        layout = QTextLayout(text, self.font())
        layout.beginLayout()
        tline = layout.createLine()
        tline.setLineWidth(1_000_000)
        layout.endLayout()

        # Anchor: widget-coordinate origin of the text rendering area.
        # cursorRect().x() = base + int(cursorToX(p)) where int() truncates.
        # Subtracting the float cursorToX(p) gives base - frac, shifting left.
        # Subtracting its floor instead recovers base exactly.
        # cursorToX returns (float, int) in PySide6 — unpack the x value only.
        cursor_to_x, _ = tline.cursorToX(self.cursorPosition())
        text_origin_x = self.cursorRect().x() - math.floor(cursor_to_x)
        fm = self.fontMetrics()

        opt = QStyleOptionFrame()
        self.initStyleOption(opt)
        contents = self.style().subElementRect(
            QStyle.SubElement.SE_LineEditContents, opt, self
        )
        cy = self.height() / 2.0

        painter = QPainter(self)
        painter.setClipRect(contents)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        for i, ch in ws:
            x0 = text_origin_x + tline.cursorToX(i)[0]
            x1 = text_origin_x + tline.cursorToX(i + 1)[0]
            if x1 < contents.left() or x0 > contents.right():
                continue
            center_x = (x0 + x1) / 2.0
            if ch == " ":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(self._SPACE_COLOR)
                r = self._DOT_RADIUS
                painter.drawEllipse(QPointF(center_x, cy), r, r)
            else:
                painter.setPen(self._TAB_COLOR)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                mw = fm.horizontalAdvance(self._TAB_MARKER)
                draw_x = int(x0 + (x1 - x0 - mw) / 2)
                painter.drawText(
                    QRect(draw_x, 0, mw, self.height()),
                    Qt.AlignmentFlag.AlignVCenter,
                    self._TAB_MARKER,
                )

        painter.end()
