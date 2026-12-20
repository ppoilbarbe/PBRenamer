"""Dialog choosing the new modification dates of a list of files."""

from __future__ import annotations

import time

from PySide6.QtCore import QDateTime, QLocale
from PySide6.QtWidgets import QDialog, QDialogButtonBox

from pbrenamer.core import redate
from pbrenamer.core.capture_date import DateSource
from pbrenamer.core.redate import RedateProblem
from pbrenamer.ui.dates import NS_PER_MS, date_text, to_qdatetime
from pbrenamer.ui.geometry_mixin import GeometryMixin
from pbrenamer.ui.redate_dialog_ui import Ui_RedateDialog

_OPTIONS_KEY = "redate_options"
_MODE_SPACED = "spaced"
_MODE_METADATA = "metadata"


def _to_ns(date: QDateTime) -> int:
    return date.toMSecsSinceEpoch() * NS_PER_MS


def _duration_text(duration_ns: int) -> str:
    """*duration_ns* as days, hours, minutes and decimal seconds, without the
    fields that are zero; rounded to the millisecond."""
    total_ms = round(duration_ns / NS_PER_MS)
    minutes, ms = divmod(total_ms, 60_000)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    fields = []
    if days:
        fields.append(_("{n} d").format(n=days))
    if hours:
        fields.append(_("{n} h").format(n=hours))
    if minutes:
        fields.append(_("{n} min").format(n=minutes))
    if ms or not fields:
        shortest = QLocale.FloatingPointPrecisionOption.FloatingPointShortest.value
        seconds = QLocale().toString(ms / 1000, "f", shortest)
        fields.append(_("{n} s").format(n=seconds))
    return " ".join(fields)


class RedateDialog(GeometryMixin, QDialog):
    """Choose the dates of *count* files, currently dated from *earliest_ns*
    to *latest_ns*; once accepted, dates() returns them.

    The earliest and latest dates are used as given, not as shown: date
    fields stop at the millisecond.

    *metadata* gives the capture date of each file, for each source (None
    where there is none); without it, the metadata mode is not offered.
    *spaced_problem*, when given, says why the evenly spaced mode is not
    offered.  With a single file, this mode only takes a start date.
    """

    def __init__(
        self,
        count: int,
        earliest_ns: int,
        latest_ns: int,
        window_state,
        parent=None,
        *,
        metadata: dict[DateSource, list[int | None]] | None = None,
        spaced_problem: str = "",
    ) -> None:
        super().__init__(parent)
        self._ui = ui = Ui_RedateDialog()
        ui.setupUi(self)
        self._init_geometry(window_state, "redate_dialog")
        self._count = count
        self._earliest = earliest_ns
        self._latest = latest_ns
        self._metadata = metadata
        self._spaced_allowed = not spaced_problem
        spaced_note = spaced_problem
        if not spaced_note and count == 1:
            spaced_note = _("1 file = 1 date")

        ui.lblEarliest.setText(date_text(earliest_ns))
        ui.lblLatest.setText(date_text(latest_ns))
        ui.dteStart.setDateTime(to_qdatetime(earliest_ns))
        ui.dteEnd.setDateTime(to_qdatetime(latest_ns))

        for radio, field in (
            (ui.radStartCustom, ui.dteStart),
            (ui.radEndCustom, ui.dteEnd),
            (ui.radEndStep, ui.spnStep),
            (ui.radEndStep, ui.cmbStepUnit),
            (ui.radModeMetadata, ui.cmbSource),
        ):
            radio.toggled.connect(field.setEnabled)
        # A single file has no end date.
        ui.radModeSpaced.toggled.connect(ui.grpStart.setEnabled)
        if count > 1:
            ui.radModeSpaced.toggled.connect(ui.grpEnd.setEnabled)
        else:
            ui.grpEnd.setEnabled(False)
        for radio in (
            ui.radModeSpaced,
            ui.radModeMetadata,
            ui.radStartEarliest,
            ui.radStartCustom,
            ui.radEndLatest,
            ui.radEndCustom,
            ui.radEndStep,
        ):
            radio.toggled.connect(self._refresh)
        ui.dteStart.dateTimeChanged.connect(self._refresh)
        ui.dteEnd.dateTimeChanged.connect(self._refresh)
        ui.spnStep.valueChanged.connect(self._refresh)
        ui.cmbStepUnit.currentIndexChanged.connect(self._refresh)
        ui.cmbSource.currentIndexChanged.connect(self._refresh)
        ui.buttonBox.accepted.connect(self.accept)
        ui.buttonBox.rejected.connect(self.reject)
        self._restore_options(spaced_note)
        self._refresh()

    def _restore_options(self, spaced_note: str) -> None:
        """Offer the modes that apply, the last ones used selected."""
        ui = self._ui
        options = self._window_state.load_options(_OPTIONS_KEY)
        index = ui.cmbSource.findData(options.get("source"))
        if index >= 0:
            ui.cmbSource.setCurrentIndex(index)
        ui.radModeMetadata.setEnabled(self._metadata is not None)
        ui.radModeSpaced.setEnabled(self._spaced_allowed)
        ui.lblSpacedNote.setText(spaced_note)
        ui.lblSpacedNote.setVisible(bool(spaced_note))
        use_metadata = self._metadata is not None and (
            not self._spaced_allowed or options.get("mode") == _MODE_METADATA
        )
        if use_metadata:
            ui.radModeMetadata.setChecked(True)

    def _save_options(self) -> None:
        mode = _MODE_METADATA if self._uses_metadata() else _MODE_SPACED
        self._window_state.save_options(
            _OPTIONS_KEY, {"mode": mode, "source": self._source().value}
        )

    def _uses_metadata(self) -> bool:
        return self._ui.radModeMetadata.isChecked()

    def _source(self) -> DateSource:
        return DateSource(self._ui.cmbSource.currentData())

    def _choice(self) -> tuple[int, int | None, int | None]:
        """(start, end, step), one of the last two being None."""
        ui = self._ui
        start = self._earliest
        if ui.radStartCustom.isChecked():
            start = _to_ns(ui.dteStart.dateTime())
        if ui.radEndStep.isChecked():
            # Rounded: the decimal value 1.001 has no exact float.
            step_ms = round(ui.spnStep.value() * 1000) * ui.cmbStepUnit.currentData()
            return start, None, step_ms * NS_PER_MS
        if ui.radEndCustom.isChecked():
            return start, _to_ns(ui.dteEnd.dateTime()), None
        return start, self._latest, None

    def dates(self) -> list[int | None]:
        """The date of each file, in nanoseconds; None for a file left
        unchanged (no capture date)."""
        if self._uses_metadata():
            return list(self._metadata[self._source()])
        return redate.compute_dates(self._count, *self._choice())

    def _spaced_problem(self) -> RedateProblem | None:
        return redate.check(self._count, *self._choice())

    def _can_accept(self) -> bool:
        if self._uses_metadata():
            return any(d is not None for d in self._metadata[self._source()])
        return self._spaced_allowed and self._spaced_problem() is None

    def _refresh(self, *_args) -> None:
        """Update the summary, the message and the OK button."""
        self._ui.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            self._can_accept()
        )
        if self._uses_metadata():
            self._refresh_metadata()
        elif self._spaced_allowed:
            self._refresh_spaced()
        else:
            self._ui.lblSummary.setText(
                _("{n} file(s) to redate.").format(n=self._count)
            )
            self._show_message("")

    def _refresh_metadata(self) -> None:
        ui = self._ui
        found = [d for d in self._metadata[self._source()] if d is not None]
        missing = self._count - len(found)
        if not found:
            ui.lblSummary.setText(_("{n} file(s) to redate.").format(n=self._count))
            self._show_message(_("No file has this date in its metadata."), error=True)
            return
        summary = _(
            "{n} file(s) to redate from their metadata,\nfrom {first} to {last}."
        ).format(n=len(found), first=date_text(min(found)), last=date_text(max(found)))
        if missing:
            summary += "\n" + _("{n} file(s) without this date left unchanged.").format(
                n=missing
            )
        ui.lblSummary.setText(summary)
        self._warn_future(max(found))

    def _refresh_spaced(self) -> None:
        ui = self._ui
        problem = self._spaced_problem()
        if problem is not None:
            ui.lblSummary.setText(_("{n} file(s) to redate.").format(n=self._count))
            self._show_message(self._problem_text(problem), error=True)
            return
        dates = self.dates()
        if self._count == 1:
            ui.lblSummary.setText(
                _("1 file to redate, to {date}.").format(date=date_text(dates[0]))
            )
            self._warn_future(dates[0])
            return
        step = (dates[-1] - dates[0]) // (self._count - 1)
        ui.lblSummary.setText(
            _("{n} file(s) to redate, {step} apart,\nfrom {first} to {last}.").format(
                n=self._count,
                step=_duration_text(step),
                first=date_text(dates[0]),
                last=date_text(dates[-1]),
            )
        )
        self._warn_future(dates[-1])

    def _warn_future(self, last_ns: int) -> None:
        if last_ns > time.time_ns():
            self._show_message(_("Warning: the last date is in the future."))
        else:
            self._show_message("")

    def _show_message(self, text: str, error: bool = False) -> None:
        label = self._ui.lblMessage
        label.setText(text)
        label.setStyleSheet("color: red;" if error else "")

    @staticmethod
    def _problem_text(problem: RedateProblem) -> str:
        if problem is RedateProblem.START_NOT_BEFORE_END:
            return _("The start date must be before the end date.")
        if problem is RedateProblem.STEP_TOO_SHORT:
            return _("The files must be at least one second apart.")
        return _("The last date is too far in the future.")

    def accept(self) -> None:
        if self._can_accept():
            self._save_options()
            super().accept()
