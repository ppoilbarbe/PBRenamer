"""Tests for redating files: computation, undo, dialog and action."""

from __future__ import annotations

import os
import time

import pytest
from PySide6.QtCore import QDateTime, QLocale
from PySide6.QtWidgets import QDialog, QDialogButtonBox

from pbrenamer.core import redate
from pbrenamer.core.capture_date import DateSource
from pbrenamer.core.redate import RedateProblem
from pbrenamer.core.undo import RedateEntry, UndoError
from pbrenamer.ui import file_actions
from pbrenamer.ui.main_window import MainWindow
from pbrenamer.ui.redate_dialog import RedateDialog, _duration_text
from pbrenamer.ui.window_state import WindowState
from tests.test_capture_date import jpeg, xmp_packet

S = redate.NS_PER_SECOND
T0 = 1_600_000_000 * S


def _file(path, mtime_ns, atime_ns=T0):
    path.write_text("x")
    os.utime(path, ns=(atime_ns, mtime_ns))
    return str(path)


def _mtime(path):
    return os.stat(path).st_mtime_ns


class TestCompute:
    @pytest.mark.parametrize(
        "kwargs", [{"end_ns": T0}, {"end_ns": T0 - S}, {"step_ns": 0}], ids=str
    )
    def test_one_file_gets_the_start_date(self, kwargs):
        assert redate.compute_dates(1, T0, **kwargs) == [T0]
        assert redate.check(1, T0, **kwargs) is None

    def test_two_files(self):
        assert redate.compute_dates(2, T0, T0 + 5 * S) == [T0, T0 + 5 * S]

    def test_end_reached_exactly(self):
        end = T0 + 10 * S + 1
        dates = redate.compute_dates(4, T0 + 7, end)
        assert dates[0] == T0 + 7
        assert dates[-1] == end
        gaps = [b - a for a, b in zip(dates, dates[1:], strict=False)]
        assert max(gaps) - min(gaps) <= 1

    def test_step(self):
        step = 1_500_000_000
        assert redate.compute_dates(3, T0 + 1, step_ns=step) == [
            T0 + 1,
            T0 + 1 + step,
            T0 + 1 + 2 * step,
        ]

    @pytest.mark.parametrize(
        ("kwargs", "expected"),
        [
            ({"end_ns": T0 + 2 * S}, None),
            ({"end_ns": T0}, RedateProblem.START_NOT_BEFORE_END),
            ({"end_ns": T0 - S}, RedateProblem.START_NOT_BEFORE_END),
            ({"end_ns": T0 + 2 * S - 1}, RedateProblem.STEP_TOO_SHORT),
            ({"step_ns": S}, None),
            ({"step_ns": S - 1}, RedateProblem.STEP_TOO_SHORT),
            ({"step_ns": redate.MAX_DATE_NS}, RedateProblem.OUT_OF_RANGE),
        ],
    )
    def test_check(self, kwargs, expected):
        assert redate.check(3, T0, **kwargs) is expected

    @pytest.mark.parametrize(
        "args", [(0, T0, T0 + S), (1, T0), (2, T0), (2, T0, T0 + S, S)], ids=str
    )
    def test_invalid_calls(self, args):
        with pytest.raises(ValueError):
            redate.compute_dates(*args)


class TestFiles:
    def test_mtimes(self, tmp_path):
        a = _file(tmp_path / "a", T0 + 9 * S)
        b = _file(tmp_path / "b", T0)
        assert redate.mtimes([a, str(tmp_path / "gone"), b]) == (T0, T0 + 9 * S)
        assert redate.mtimes([str(tmp_path / "gone")]) is None

    def test_apply_and_undo(self, tmp_path):
        a = _file(tmp_path / "a", T0 + 100, atime_ns=T0 + 3 * S)
        b = _file(tmp_path / "b", T0 + 200)
        gone = str(tmp_path / "gone")
        before = [_mtime(a), _mtime(b)]
        done, errors = redate.apply_dates(
            [a, gone, b], [T0 + 10 * S, T0 + 11 * S, T0 + 12 * S]
        )
        assert done == [(a, before[0]), (b, before[1])]
        assert len(errors) == 1 and errors[0].startswith("gone: ")
        assert (_mtime(a), _mtime(b)) == (T0 + 10 * S, T0 + 12 * S)
        assert os.stat(a).st_atime_ns == T0 + 3 * S
        RedateEntry(done).undo()
        assert [_mtime(a), _mtime(b)] == before
        assert os.stat(a).st_atime_ns == T0 + 3 * S

    def test_apply_skips_missing_dates(self, tmp_path):
        a = _file(tmp_path / "a", T0 + 100)
        b = _file(tmp_path / "b", T0 + 200)
        done, errors = redate.apply_dates([a, b], [None, T0 + 5 * S])
        assert (done, errors) == ([(b, T0 + 200)], [])
        assert (_mtime(a), _mtime(b)) == (T0 + 100, T0 + 5 * S)

    def test_metadata_dates(self, tmp_path):
        a = jpeg(
            tmp_path / "a.jpg",
            DateTimeOriginal="2021:06:15 10:20:30",
            OffsetTimeOriginal="+00:00",
        )
        a_xmp = str(tmp_path / "a.xmp")
        (tmp_path / "a.xmp").write_bytes(
            xmp_packet(exif_DateTimeDigitized="2022-01-01T00:00:00Z")
        )
        b = _file(tmp_path / "b.txt", T0)
        base_of = {a_xmp: a}.get
        result = redate.metadata_dates(
            [a, a_xmp, b], lambda p: base_of(p, p), {a: [a_xmp]}
        )
        shot, scanned = 1_623_752_430 * S, 1_640_995_200 * S
        assert result == {
            DateSource.ORIGINAL: [shot, shot, None],
            DateSource.DIGITIZED: [scanned, scanned, None],
        }

    def test_metadata_dates_cancelled(self, tmp_path):
        paths = [_file(tmp_path / n, T0) for n in "abc"]
        steps = iter([True, False])
        assert redate.metadata_dates(paths, str, {}, lambda: next(steps)) is None

    def test_undo_reports_failures_and_goes_on(self, tmp_path):
        a = _file(tmp_path / "a", T0 + S)
        with pytest.raises(UndoError, match="gone: "):
            RedateEntry([(a, T0), (str(tmp_path / "gone"), T0)]).undo()
        assert _mtime(a) == T0


def _dialog(
    qtbot, count=3, earliest=T0 + 123, latest=T0 + 10 * S + 456, state=None, **kw
):
    dialog = RedateDialog(count, earliest, latest, state or WindowState(), **kw)
    qtbot.addWidget(dialog)
    return dialog


SHOT = {DateSource.ORIGINAL: [T0 + 5 * S, None, T0], DateSource.DIGITIZED: [None] * 3}


def _ok(dialog):
    return dialog._ui.buttonBox.button(QDialogButtonBox.StandardButton.Ok)


class TestDialog:
    def test_defaults_keep_full_precision(self, qtbot):
        dialog = _dialog(qtbot)
        dates = dialog.dates()
        assert (dates[0], dates[-1]) == (T0 + 123, T0 + 10 * S + 456)
        assert _ok(dialog).isEnabled()
        assert dialog._ui.lblMessage.text() == ""

    def test_custom_dates(self, qtbot):
        dialog = _dialog(qtbot)
        ui = dialog._ui
        assert not ui.dteStart.isEnabled() and not ui.dteEnd.isEnabled()
        ui.radStartCustom.setChecked(True)
        ui.radEndCustom.setChecked(True)
        assert ui.dteStart.isEnabled() and ui.dteEnd.isEnabled()
        ui.dteStart.setDateTime(QDateTime.fromMSecsSinceEpoch(T0 // 10**6 + 250))
        ui.dteEnd.setDateTime(QDateTime.fromMSecsSinceEpoch(T0 // 10**6 + 4250))
        start = T0 + 250_000_000
        assert dialog.dates() == [start, start + 2 * S, start + 4 * S]

    def test_step(self, qtbot):
        dialog = _dialog(qtbot)
        dialog._ui.radEndStep.setChecked(True)
        assert dialog._ui.spnStep.isEnabled()
        dialog._ui.spnStep.setValue(1.001)
        step = 1_001_000_000
        start = T0 + 123
        assert dialog.dates() == [start, start + step, start + 2 * step]

    def test_step_unit(self, qtbot):
        dialog = _dialog(qtbot, count=2)
        ui = dialog._ui
        assert not ui.cmbStepUnit.isEnabled()
        ui.radEndStep.setChecked(True)
        assert ui.cmbStepUnit.isEnabled()
        ui.spnStep.setValue(1.5)
        steps = []
        for index in range(ui.cmbStepUnit.count()):
            ui.cmbStepUnit.setCurrentIndex(index)
            first, last = dialog.dates()
            steps.append((last - first) / S)
        assert steps == [1.5, 90, 5400, 129600]
        assert "1 d 12 h apart" in ui.lblSummary.text()

    @pytest.mark.parametrize(
        ("duration_ms", "expected"),
        [
            (1000, "1 s"),
            (1500, "1.5 s"),
            (60_000, "1 min"),
            (3_600_000, "1 h"),
            (86_400_000, "1 d"),
            (86_400_000 * 400 + 5_025, "400 d 5.025 s"),
            (93_784_250, "1 d 2 h 3 min 4.25 s"),
        ],
    )
    def test_duration_text(self, duration_ms, expected):
        previous = QLocale()
        QLocale.setDefault(QLocale.c())
        try:
            assert _duration_text(duration_ms * 10**6) == expected
            # Rounded without showing 60 s.
            assert _duration_text(duration_ms * 10**6 - 1) == expected
        finally:
            QLocale.setDefault(previous)

    def test_errors_disable_ok(self, qtbot):
        dialog = _dialog(qtbot, earliest=T0, latest=T0)
        assert not _ok(dialog).isEnabled()
        assert "before" in dialog._ui.lblMessage.text()
        dialog.accept()
        assert dialog.result() != QDialog.DialogCode.Accepted
        dialog._ui.radEndStep.setChecked(True)
        assert _ok(dialog).isEnabled()
        dialog._ui.spnStep.setValue(0.999)
        assert not _ok(dialog).isEnabled()
        assert "one second" in dialog._ui.lblMessage.text()

    def test_out_of_range(self, qtbot):
        dialog = _dialog(qtbot, count=1000)
        dialog._ui.radEndStep.setChecked(True)
        dialog._ui.spnStep.setValue(dialog._ui.spnStep.maximum())
        assert not _ok(dialog).isEnabled()
        assert "too far" in dialog._ui.lblMessage.text()

    def test_future_is_only_a_warning(self, qtbot):
        dialog = _dialog(qtbot, latest=time.time_ns() + 3600 * S)
        assert _ok(dialog).isEnabled()
        assert "future" in dialog._ui.lblMessage.text()


class TestDialogMetadata:
    def test_not_offered_without_metadata(self, qtbot):
        dialog = _dialog(qtbot)
        assert not dialog._ui.radModeMetadata.isEnabled()
        assert dialog._ui.radModeSpaced.isChecked()

    def test_metadata_mode(self, qtbot):
        dialog = _dialog(qtbot, metadata=SHOT)
        ui = dialog._ui
        assert not ui.cmbSource.isEnabled()
        ui.radModeMetadata.setChecked(True)
        assert ui.cmbSource.isEnabled()
        assert not ui.grpStart.isEnabled() and not ui.grpEnd.isEnabled()
        assert dialog.dates() == [T0 + 5 * S, None, T0]
        assert _ok(dialog).isEnabled()
        summary = ui.lblSummary.text()
        assert summary.startswith("2 file(s) to redate from their metadata")
        assert "1 file(s) without this date left unchanged." in summary
        ui.cmbSource.setCurrentIndex(ui.cmbSource.findData("digitized"))
        assert not _ok(dialog).isEnabled()
        assert "No file" in ui.lblMessage.text()
        dialog.accept()
        assert dialog.result() != QDialog.DialogCode.Accepted
        ui.radModeSpaced.setChecked(True)
        assert ui.grpStart.isEnabled() and _ok(dialog).isEnabled()

    def test_future_warning(self, qtbot):
        future = time.time_ns() + 3600 * S
        metadata = {source: [future, None] for source in DateSource}
        dialog = _dialog(qtbot, count=2, metadata=metadata)
        dialog._ui.radModeMetadata.setChecked(True)
        assert _ok(dialog).isEnabled()
        assert "future" in dialog._ui.lblMessage.text()

    def test_spaced_not_offered(self, qtbot):
        problem = "Only in a single folder."
        dialog = _dialog(qtbot, metadata=SHOT, spaced_problem=problem)
        ui = dialog._ui
        assert not ui.radModeSpaced.isEnabled()
        assert ui.radModeMetadata.isChecked()
        assert ui.lblSpacedNote.text() == problem
        assert dialog.dates() == SHOT[DateSource.ORIGINAL]

    def test_one_file_spaced(self, qtbot):
        metadata = {source: SHOT[source][:1] for source in DateSource}
        dialog = _dialog(qtbot, count=1, earliest=T0, latest=T0, metadata=metadata)
        ui = dialog._ui
        assert ui.radModeSpaced.isEnabled() and ui.radModeSpaced.isChecked()
        assert ui.lblSpacedNote.text() == "1 file = 1 date"
        assert ui.grpStart.isEnabled() and not ui.grpEnd.isEnabled()
        assert _ok(dialog).isEnabled()
        assert dialog.dates() == [T0]
        assert ui.lblSummary.text().startswith("1 file to redate, to ")
        ui.radStartCustom.setChecked(True)
        ui.dteStart.setDateTime(QDateTime.fromMSecsSinceEpoch(T0 // 10**6 + 250))
        assert dialog.dates() == [T0 + 250_000_000]
        ui.radModeMetadata.setChecked(True)
        ui.radModeSpaced.setChecked(True)
        assert ui.grpStart.isEnabled() and not ui.grpEnd.isEnabled()

    def test_options_remembered(self, qtbot, tmp_path):
        state = WindowState(tmp_path / "state.json")
        dialog = _dialog(qtbot, metadata=SHOT, state=state)
        dialog._ui.radModeMetadata.setChecked(True)
        dialog._ui.cmbSource.setCurrentIndex(1)
        dialog._ui.cmbSource.setCurrentIndex(0)
        dialog.accept()
        again = _dialog(qtbot, metadata=SHOT, state=state)
        assert again._ui.radModeMetadata.isChecked()
        assert again._ui.cmbSource.currentData() == "original"
        # Not offered this time: the evenly spaced mode is used.
        third = _dialog(qtbot, state=state)
        assert third._ui.radModeSpaced.isChecked()


@pytest.fixture
def window(qtbot, qapp):
    w = MainWindow()
    qtbot.addWidget(w)
    qapp.processEvents()  # the deferred navigation of the startup
    return w


@pytest.fixture
def modal(monkeypatch):
    """Accept the dialogs with a step of 2 s, and record the modal calls."""
    record = {"dialogs": [], "warn": [], "accept": True, "metadata": False}

    def exec_dialog(dialog):
        record["dialogs"].append((dialog._count, dialog._earliest, dialog._latest))
        record["last"] = dialog
        if not record["accept"]:
            return QDialog.DialogCode.Rejected
        if record["metadata"]:
            dialog._ui.radModeMetadata.setChecked(True)
        else:
            dialog._ui.radEndStep.setChecked(True)
            dialog._ui.spnStep.setValue(2)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(file_actions, "_exec_dialog", exec_dialog)
    monkeypatch.setattr(
        file_actions,
        "_warn",
        lambda _p, _t, text, details="": record["warn"].append((text, details)),
    )
    return record


def _select(window, *names):
    window._ui.tblFiles.clearSelection()
    for item in window._files.all_items():
        if item.text(0).split("\n")[0] in names:
            item.setSelected(True)


class TestAction:
    @pytest.fixture
    def files(self, tmp_path):
        """a, b, c, from the latest to the earliest, and a folder."""
        (tmp_path / "dir").mkdir()
        return {
            name: _file(tmp_path / f"{name}.txt", T0 + offset * S)
            for name, offset in (("a", 30), ("b", 20), ("c", 10))
        }

    def _offsets(self, files):
        return {name: (_mtime(p) - T0) // S for name, p in files.items()}

    def test_every_listed_file_without_selection(self, window, tmp_path, files, modal):
        window._ui.cmbMode.setCurrentIndex(2)  # files and folders
        window._files.set_directory(str(tmp_path))
        assert str(tmp_path / "dir") in window._files.listed_paths()
        window._ui.tblFiles.clearSelection()
        window._ui.actionFileRedate.trigger()
        assert modal["dialogs"] == [(3, T0 + 10 * S, T0 + 30 * S)]
        assert self._offsets(files) == {"a": 10, "b": 12, "c": 14}
        assert window.statusBar().currentMessage() == "3 file(s) redated."
        window._renames.undo()
        assert self._offsets(files) == {"a": 30, "b": 20, "c": 10}

    def test_selection_only_and_kept(self, window, tmp_path, files, modal):
        window._files.set_directory(str(tmp_path))
        _select(window, "a.txt", "b.txt")
        window._ui.actionFileRedate.trigger()
        assert self._offsets(files) == {"a": 20, "b": 22, "c": 10}
        assert window._files.selected_paths() == [files["a"], files["b"]]

    def test_displayed_order(self, window, tmp_path, files, modal):
        window._ui.chkSortByDate.setChecked(True)
        window._ui.chkSortReverse.setChecked(True)
        os.utime(files["b"], ns=(T0, T0 + 40 * S))
        window._files.set_directory(str(tmp_path))
        window._ui.actionFileRedate.trigger()
        assert self._offsets(files) == {"b": 10, "a": 12, "c": 14}

    def test_enabled_from_one_file(self, window, tmp_path, files):
        window._ui.cmbMode.setCurrentIndex(2)
        window._files.set_directory(str(tmp_path))
        action = window._ui.actionFileRedate
        assert action.isEnabled()
        _select(window, "dir")
        assert not action.isEnabled()
        _select(window, "a.txt", "dir")
        assert action.isEnabled()

    def test_cancelled(self, window, tmp_path, files, modal):
        modal["accept"] = False
        window._files.set_directory(str(tmp_path))
        window._ui.actionFileRedate.trigger()
        assert len(modal["dialogs"]) == 1
        assert self._offsets(files) == {"a": 30, "b": 20, "c": 10}
        assert not window._undo.can_undo()

    def test_recursive_offers_metadata_only(self, window, tmp_path, files, modal):
        window._files.set_directory(str(tmp_path))
        window._ui.chkRecursive.setChecked(True)
        assert window._ui.actionFileRedate.isEnabled()
        window._ui.actionFileRedate.trigger()
        ui = modal["last"]._ui
        assert not ui.radModeSpaced.isEnabled()
        assert "single folder" in ui.lblSpacedNote.text()
        # No capture date in text files: nothing changes.
        assert self._offsets(files) == {"a": 30, "b": 20, "c": 10}
        assert not window._undo.can_undo()

    @pytest.mark.parametrize("sidecar_mode", [True, False])
    def test_metadata(self, window, tmp_path, modal, sidecar_mode):
        a = jpeg(
            tmp_path / "a.jpg",
            DateTimeOriginal="2021:06:15 10:20:30",
            OffsetTimeOriginal="+00:00",
        )
        (tmp_path / "a.xmp").write_bytes(
            xmp_packet(exif_DateTimeOriginal="2019-12-31T23:59:59Z")
        )
        b = jpeg(
            tmp_path / "b.jpg",
            DateTimeOriginal="2020:02:02 02:02:02",
            OffsetTimeOriginal="+00:00",
        )
        c = _file(tmp_path / "c.txt", T0)
        a_xmp = str(tmp_path / "a.xmp")
        before = {p: _mtime(p) for p in (a, a_xmp, b, c)}
        modal["metadata"] = True
        window._ui.chkSidecarMode.setChecked(sidecar_mode)
        window._files.set_directory(str(tmp_path))
        window._ui.tblFiles.clearSelection()
        window._ui.actionFileRedate.trigger()
        assert _mtime(a) == 1_577_836_799 * S  # from the sidecar
        assert _mtime(b) == 1_580_608_922 * S
        assert _mtime(c) == T0
        # A sidecar follows its main file in sidecar mode only.
        expected = _mtime(a) if sidecar_mode else before[a_xmp]
        assert _mtime(a_xmp) == expected
        assert window.statusBar().currentMessage() == (
            f"{3 if sidecar_mode else 2} file(s) redated."
        )
        window._renames.undo()
        assert {p: _mtime(p) for p in before} == before

    def test_failure_reported(self, window, tmp_path, files, modal, monkeypatch):
        real = redate.set_mtime

        def set_mtime(path, date):
            if path == files["b"]:
                raise PermissionError("denied")
            return real(path, date)

        monkeypatch.setattr(redate, "set_mtime", set_mtime)
        window._files.set_directory(str(tmp_path))
        window._ui.actionFileRedate.trigger()
        assert self._offsets(files) == {"a": 10, "b": 20, "c": 14}
        assert modal["warn"] == [
            ("1 file(s) could not be redated.", "b.txt: denied"),
        ]
        assert len(window._undo) == 1

    @pytest.mark.parametrize("sidecar_mode", [True, False])
    def test_sidecars(self, window, tmp_path, modal, sidecar_mode):
        files = {
            name: _file(tmp_path / name, T0 + offset * S)
            for name, offset in (
                ("a.jpg", 10),
                ("a.xmp", 90),
                ("a-1.jpg", 20),
                ("b.jpg", 30),
            )
        }
        window._ui.chkSidecarMode.setChecked(sidecar_mode)
        window._files.set_directory(str(tmp_path))
        window._ui.tblFiles.clearSelection()
        listed = window._files.listed_paths()
        window._ui.actionFileRedate.trigger()
        latest = 30 if sidecar_mode else 90
        assert modal["dialogs"] == [(4, T0 + 10 * S, T0 + latest * S)]
        assert [(_mtime(p) - T0) // S for p in listed] == [10, 12, 14, 16]
        if sidecar_mode:
            assert listed.index(files["a.xmp"]) == listed.index(files["a.jpg"]) + 1
