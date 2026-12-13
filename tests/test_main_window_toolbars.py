"""Tests for the toolbars of the main window (options, File and Images):
layout saved with the window, Reset, the entries offered to hide them,
icon size and tooltips of the action buttons."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QSize, Qt

import pbrenamer.ui.main_window as _mwmod
from pbrenamer import settings
from pbrenamer.ui.main_window import MainWindow
from pbrenamer.ui.window_state import WindowState

_TOP = Qt.ToolBarArea.TopToolBarArea
_BOTTOM = Qt.ToolBarArea.BottomToolBarArea


@pytest.fixture
def open_window(qtbot):
    """Return a function that opens a main window, shown so that the saved
    layout is restored."""

    def open_():
        w = MainWindow()
        qtbot.addWidget(w)
        w.show()
        qtbot.waitExposed(w)
        return w

    return open_


def _areas(window) -> list:
    ui = window._ui
    return [
        window.toolBarArea(bar)
        for bar in (ui.tbrDisplay, ui.tbrSort, ui.tbrRenaming, ui.tbrFilters)
    ]


def test_default_layout(open_window):
    w = open_window()
    assert _areas(w) == [_TOP] * 4
    for bar in (*w._ui.hideableToolbars, w._ui.tbrFilters):
        assert not bar.isHidden()
        assert not bar.isFloatable()
    for bar in w._ui.fileImageToolbars:
        assert bar.isHidden()
        assert not bar.isFloatable()


def test_layout_restored_by_second_window(open_window):
    w = open_window()
    w._ui.tbrSort.hide()
    w.addToolBar(_BOTTOM, w._ui.tbrRenaming)
    w.close()

    w2 = open_window()
    assert w2._ui.tbrSort.isHidden()
    assert w2.toolBarArea(w2._ui.tbrRenaming) == _BOTTOM
    assert not w2._ui.tbrDisplay.isHidden()


def test_other_version_ignored(open_window, monkeypatch):
    w = open_window()
    w._ui.tbrSort.hide()
    w.addToolBar(_BOTTOM, w._ui.tbrRenaming)
    w.close()

    monkeypatch.setattr(_mwmod, "_TOOLBARS_VERSION", _mwmod._TOOLBARS_VERSION + 1)
    w2 = open_window()
    assert not w2._ui.tbrSort.isHidden()
    assert _areas(w2) == [_TOP] * 4


def test_damaged_layout_ignored(open_window):
    WindowState().save_toolbars(b"not a layout")
    w = open_window()
    assert _areas(w) == [_TOP] * 4


def test_reset(open_window):
    w = open_window()
    w._ui.tbrDisplay.hide()
    w.addToolBar(_BOTTOM, w._ui.tbrSort)
    w._ui.tbrFile.show()
    w.addToolBar(Qt.ToolBarArea.LeftToolBarArea, w._ui.tbrImages)
    w._ui.tbrImages.show()
    w._ui.actionToolbarsReset.trigger()
    assert _areas(w) == [_TOP] * 4
    assert not w._ui.tbrDisplay.isHidden()
    for bar in w._ui.fileImageToolbars:
        assert bar.isHidden()
        assert w.toolBarArea(bar) == _TOP


def test_filters_shown_even_if_saved_hidden(open_window):
    w = open_window()
    w._ui.tbrFilters.hide()
    w.close()

    w2 = open_window()
    assert not w2._ui.tbrFilters.isHidden()


def test_toolbars_menu_and_popup_have_no_entry_for_filters(open_window):
    w = open_window()
    ui = w._ui
    expected = [
        bar.toggleViewAction() for bar in (*ui.hideableToolbars, *ui.fileImageToolbars)
    ]
    for actions in (ui.menuToolbars.actions(), w.createPopupMenu().actions()):
        assert ui.tbrFilters.toggleViewAction() not in actions
        assert [a for a in actions if a in expected] == expected
        assert ui.actionToolbarsReset in actions


# ── File and Images toolbars ──────────────────────────────────────────────────


def _buttons(bar) -> list:
    return [a for a in bar.actions() if not a.isSeparator()]


def test_file_and_images_buttons(open_window):
    ui = open_window()._ui
    assert _buttons(ui.tbrFile) == [
        ui.actionFileOpen,
        ui.actionFileOpenWith,
        ui.actionFileTemplate,
        ui.actionFileRedate,
        ui.actionFileDelete,
        ui.actionFileOrphans,
        ui.actionFileInfo,
        ui.actionRefresh,
    ]
    assert _buttons(ui.tbrImages) == [
        ui.actionImageView,
        ui.actionRotateLeft,
        ui.actionRotate180,
        ui.actionRotateRight,
        ui.actionRotateExif,
        ui.actionResetExif,
    ]
    for bar in ui.fileImageToolbars:
        assert bar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly


def test_shown_action_toolbars_restored(open_window):
    w = open_window()
    w._ui.tbrFile.show()
    w.addToolBar(Qt.ToolBarArea.LeftToolBarArea, w._ui.tbrImages)
    w._ui.tbrImages.show()
    w.close()

    w2 = open_window()
    assert not w2._ui.tbrFile.isHidden()
    assert not w2._ui.tbrImages.isHidden()
    assert w2.toolBarArea(w2._ui.tbrImages) == Qt.ToolBarArea.LeftToolBarArea


def test_layout_saved_before_action_toolbars_kept(open_window):
    """A layout saved without the File and Images toolbars is still
    restored; both stay hidden."""
    w = open_window()
    for bar in w._ui.fileImageToolbars:
        w.removeToolBar(bar)
    w._ui.tbrSort.hide()
    w.addToolBar(_BOTTOM, w._ui.tbrRenaming)
    w.close()

    w2 = open_window()
    assert w2._ui.tbrSort.isHidden()
    assert w2.toolBarArea(w2._ui.tbrRenaming) == _BOTTOM
    for bar in w2._ui.fileImageToolbars:
        assert bar.isHidden()


def test_icon_size_follows_setting(open_window, monkeypatch):
    from pbrenamer.ui.settings_dialog import SettingsDialog

    settings.set_toolbar_icon_size(24)
    settings.set_button_icon_size(16)
    w = open_window()
    assert w._ui.tbrFile.iconSize() == QSize(24, 24)

    def exec_(_self):
        settings.set_toolbar_icon_size(48)
        return 1

    monkeypatch.setattr(SettingsDialog, "exec", exec_)
    w._on_settings()
    for bar in w._ui.fileImageToolbars:
        assert bar.iconSize() == QSize(48, 48)
        for action in _buttons(bar):
            assert bar.widgetForAction(action).iconSize() == QSize(48, 48)


def test_tooltip_gives_name_and_shortcut(open_window):
    from pbrenamer.ui.widgets import action_tooltip

    ui = open_window()._ui
    assert action_tooltip(ui.actionFileOpen) == "Open (Ctrl+O)"
    assert action_tooltip(ui.actionFileTemplate) == "Template"
    # The menus keep the action's own tooltip.
    assert ui.actionFileOpen.toolTip() == "Open with the default application"


def test_tooltip_event_shows_name_and_shortcut(open_window, monkeypatch):
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QApplication, QToolTip

    w = open_window()
    w._ui.tbrImages.show()
    shown = []
    monkeypatch.setattr(
        QToolTip, "showText", lambda _pos, text, *_a: shown.append(text)
    )
    button = w._ui.tbrImages.widgetForAction(w._ui.actionRotateLeft)
    QApplication.sendEvent(button, QHelpEvent(QEvent.Type.ToolTip, QPoint(), QPoint()))
    assert shown == ["Rotate 90° left (F6)"]
