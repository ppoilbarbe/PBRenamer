"""Dialog choosing the new modification dates of a list of files."""

from __future__ import annotations

import time

from PySide6.QtCore import QDateTime, QLocale
from PySide6.QtWidgets import QDialog, QDialogButtonBox

from pbrenamer.core import redate
from pbrenamer.core.redate import RedateProblem
from pbrenamer.ui.dates import NS_PER_MS, date_text, to_qdatetime
from pbrenamer.ui.geometry_mixin import GeometryMixin
from pbrenamer.ui.redate_dialog_ui import Ui_RedateDialog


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
    """

    def __init__(
        self,
        count: int,
        earliest_ns: int,
        latest_ns: int,
        window_state,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._ui = ui = Ui_RedateDialog()
        ui.setupUi(self)
        self._init_geometry(window_state, "redate_dialog")
        self._count = count
        self._earliest = earliest_ns
        self._latest = latest_ns

        ui.lblEarliest.setText(date_text(earliest_ns))
        ui.lblLatest.setText(date_text(latest_ns))
        ui.dteStart.setDateTime(to_qdatetime(earliest_ns))
        ui.dteEnd.setDateTime(to_qdatetime(latest_ns))

        for radio, field in (
            (ui.radStartCustom, ui.dteStart),
            (ui.radEndCustom, ui.dteEnd),
            (ui.radEndStep, ui.spnStep),
            (ui.radEndStep, ui.cmbStepUnit),
        ):
            radio.toggled.connect(field.setEnabled)
        for radio in (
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
        ui.buttonBox.accepted.connect(self.accept)
        ui.buttonBox.rejected.connect(self.reject)
        self._refresh()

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

    def dates(self) -> list[int]:
        """The date of each file, in nanoseconds."""
        return redate.compute_dates(self._count, *self._choice())

    def _refresh(self, *_args) -> None:
        """Update the summary, the message and the OK button."""
        ui = self._ui
        problem = redate.check(self._count, *self._choice())
        ui.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            problem is None
        )
        if problem is not None:
            ui.lblSummary.setText(_("{n} file(s) to redate.").format(n=self._count))
            self._show_message(self._problem_text(problem), error=True)
            return
        dates = self.dates()
        step = (dates[-1] - dates[0]) // (self._count - 1)
        ui.lblSummary.setText(
            _("{n} file(s) to redate, {step} apart,\nfrom {first} to {last}.").format(
                n=self._count,
                step=_duration_text(step),
                first=date_text(dates[0]),
                last=date_text(dates[-1]),
            )
        )
        if dates[-1] > time.time_ns():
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
        if redate.check(self._count, *self._choice()) is None:
            super().accept()
