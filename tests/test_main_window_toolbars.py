"""Tests for the option toolbars of the main window: layout saved with the
window, Reset, and the entries offered to hide them."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

import pbrenamer.ui.main_window as _mwmod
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
    w._ui.actionToolbarsReset.trigger()
    assert _areas(w) == [_TOP] * 4
    assert not w._ui.tbrDisplay.isHidden()


def test_filters_shown_even_if_saved_hidden(open_window):
    w = open_window()
    w._ui.tbrFilters.hide()
    w.close()

    w2 = open_window()
    assert not w2._ui.tbrFilters.isHidden()


def test_toolbars_menu_and_popup_have_no_entry_for_filters(open_window):
    w = open_window()
    ui = w._ui
    expected = [bar.toggleViewAction() for bar in ui.hideableToolbars]
    for actions in (ui.menuToolbars.actions(), w.createPopupMenu().actions()):
        assert ui.tbrFilters.toggleViewAction() not in actions
        assert [a for a in actions if a in expected] == expected
        assert ui.actionToolbarsReset in actions
