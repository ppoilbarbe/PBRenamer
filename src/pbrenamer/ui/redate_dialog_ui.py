"""UI layout for the Redate dialog."""

from PySide6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QDialogButtonBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QVBoxLayout,
)

from pbrenamer.ui.dates import DATE_FORMAT


def _date_edit(parent) -> QDateTimeEdit:
    edit = QDateTimeEdit(parent)
    edit.setDisplayFormat(DATE_FORMAT)
    edit.setCalendarPopup(True)
    edit.setEnabled(False)
    return edit


class Ui_RedateDialog:
    def setupUi(self, dialog):
        dialog.setMinimumWidth(460)
        dialog.setWindowTitle(_("Redate"))

        layout = QVBoxLayout(dialog)

        lbl_intro = QLabel(
            _(
                "The modification dates are set again: evenly spaced in the"
                " order of the list, or to the date each image was taken."
            ),
            dialog,
        )
        lbl_intro.setWordWrap(True)
        layout.addWidget(lbl_intro)

        # ── Mode ──────────────────────────────────────────────────────────────
        grp_mode = QGroupBox(_("New dates"), dialog)
        mode = QGridLayout(grp_mode)
        mode.setColumnStretch(1, 1)
        self.radModeSpaced = QRadioButton(_("Evenly spaced"), grp_mode)
        self.radModeSpaced.setToolTip(
            _("In the order of the list: the first file gets the start date")
        )
        self.radModeSpaced.setChecked(True)
        self.lblSpacedNote = QLabel(grp_mode)
        self.lblSpacedNote.setWordWrap(True)
        self.lblSpacedNote.setVisible(False)
        self.radModeMetadata = QRadioButton(_("From the metadata:"), grp_mode)
        self.radModeMetadata.setToolTip(
            _(
                "Date read in the XMP sidecar, the EXIF or the XMP of each"
                " image; a sidecar gets the date of its main file"
            )
        )
        # Data of each entry: DateSource value.
        self.cmbSource = QComboBox(grp_mode)
        self.cmbSource.addItem(_("Shooting date"), "original")
        self.cmbSource.addItem(_("Digitization date"), "digitized")
        self.cmbSource.setToolTip(
            _("When an image lacks this date, its other date is used")
        )
        self.cmbSource.setEnabled(False)
        mode.addWidget(self.radModeSpaced, 0, 0)
        mode.addWidget(self.lblSpacedNote, 0, 1)
        mode.addWidget(self.radModeMetadata, 1, 0)
        mode.addWidget(self.cmbSource, 1, 1)
        layout.addWidget(grp_mode)

        # ── Start ─────────────────────────────────────────────────────────────
        self.grpStart = grp_start = QGroupBox(_("Start date"), dialog)
        start = QGridLayout(grp_start)
        start.setColumnStretch(1, 1)
        self.radStartEarliest = QRadioButton(_("Earliest date"), grp_start)
        self.radStartEarliest.setToolTip(_("Earliest current date of the files"))
        self.radStartEarliest.setChecked(True)
        self.lblEarliest = QLabel(grp_start)
        self.radStartCustom = QRadioButton(_("Date:"), grp_start)
        self.dteStart = _date_edit(grp_start)
        start.addWidget(self.radStartEarliest, 0, 0)
        start.addWidget(self.lblEarliest, 0, 1)
        start.addWidget(self.radStartCustom, 1, 0)
        start.addWidget(self.dteStart, 1, 1)
        layout.addWidget(grp_start)

        # ── End ───────────────────────────────────────────────────────────────
        self.grpEnd = grp_end = QGroupBox(_("End date"), dialog)
        end = QGridLayout(grp_end)
        end.setColumnStretch(1, 1)
        self.radEndLatest = QRadioButton(_("Latest date"), grp_end)
        self.radEndLatest.setToolTip(_("Latest current date of the files"))
        self.radEndLatest.setChecked(True)
        self.lblLatest = QLabel(grp_end)
        self.radEndCustom = QRadioButton(_("Date:"), grp_end)
        self.dteEnd = _date_edit(grp_end)
        self.radEndStep = QRadioButton(_("Fixed step:"), grp_end)
        self.radEndStep.setToolTip(
            _("Time between two files; the end date depends on their number")
        )
        self.spnStep = QDoubleSpinBox(grp_end)
        self.spnStep.setDecimals(3)
        self.spnStep.setRange(0, 999_999_999)
        self.spnStep.setValue(1)
        self.spnStep.setEnabled(False)
        # Data of each entry: seconds in the unit.
        self.cmbStepUnit = QComboBox(grp_end)
        self.cmbStepUnit.addItem(_("s"), 1)
        self.cmbStepUnit.addItem(_("min"), 60)
        self.cmbStepUnit.addItem(_("h"), 3600)
        self.cmbStepUnit.addItem(_("day"), 86400)
        self.cmbStepUnit.setToolTip(_("Unit of the step: 1.5 day is 1 day 12 hours"))
        self.cmbStepUnit.setEnabled(False)
        step = QHBoxLayout()
        step.addWidget(self.spnStep, 1)
        step.addWidget(self.cmbStepUnit)
        end.addWidget(self.radEndLatest, 0, 0)
        end.addWidget(self.lblLatest, 0, 1)
        end.addWidget(self.radEndCustom, 1, 0)
        end.addWidget(self.dteEnd, 1, 1)
        end.addWidget(self.radEndStep, 2, 0)
        end.addLayout(step, 2, 1)
        layout.addWidget(grp_end)

        # ── Summary ───────────────────────────────────────────────────────────
        self.lblSummary = QLabel(dialog)
        self.lblSummary.setWordWrap(True)
        layout.addWidget(self.lblSummary)
        self.lblMessage = QLabel(dialog)
        self.lblMessage.setWordWrap(True)
        layout.addWidget(self.lblMessage)
        layout.addStretch(1)

        self.buttonBox = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            dialog,
        )
        layout.addWidget(self.buttonBox)
