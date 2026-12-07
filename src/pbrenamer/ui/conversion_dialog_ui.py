"""UI layout for the Conversion Tables dialog."""

from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QSizePolicy,
    QSpacerItem,
    QTableWidget,
    QToolButton,
    QVBoxLayout,
)


def _tool_button(parent, tooltip: str) -> QToolButton:
    btn = QToolButton(parent)
    btn.setAutoRaise(True)
    btn.setToolTip(tooltip)
    return btn


def _button_row(*buttons: QToolButton) -> QHBoxLayout:
    row = QHBoxLayout()
    for btn in buttons:
        row.addWidget(btn)
    row.addItem(
        QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
    )
    return row


class Ui_ConversionDialog:
    def setupUi(self, dialog):
        dialog.setMinimumSize(560, 420)
        dialog.resize(680, 480)
        dialog.setWindowTitle(_("Conversion Tables"))

        layout = QVBoxLayout(dialog)

        lbl_intro = QLabel(
            _(
                "A conversion table replaces a value by another one: with a"
                " table named “months”, the replacement field {1:%months%}"
                " turns “January” into “01”. The tables belong to the current"
                " profile."
            ),
            dialog,
        )
        lbl_intro.setWordWrap(True)
        layout.addWidget(lbl_intro)

        body = QHBoxLayout()
        layout.addLayout(body, 1)

        # ── Tables ────────────────────────────────────────────────────────────
        grp_tables = QGroupBox(_("Tables"), dialog)
        tables_layout = QVBoxLayout(grp_tables)
        self.lstTables = QListWidget(grp_tables)
        self.lstTables.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tables_layout.addWidget(self.lstTables)
        self.btnTableAdd = _tool_button(grp_tables, _("Add a table"))
        self.btnTableRename = _tool_button(grp_tables, _("Rename the selected table"))
        self.btnTableDelete = _tool_button(grp_tables, _("Delete the selected table"))
        tables_layout.addLayout(
            _button_row(self.btnTableAdd, self.btnTableRename, self.btnTableDelete)
        )
        body.addWidget(grp_tables, 1)

        # ── Selected table ────────────────────────────────────────────────────
        self.grpTable = QGroupBox(_("Table"), dialog)
        table_layout = QVBoxLayout(self.grpTable)

        self.chkCase = QCheckBox(_("Case sensitive"), self.grpTable)
        self.chkCase.setToolTip(
            _(
                "Checked: a value must match an entry exactly.<br>"
                "Unchecked: case and accents are ignored."
            )
        )
        table_layout.addWidget(self.chkCase)

        self.chkError = QCheckBox(_("Error if not found"), self.grpTable)
        self.chkError.setToolTip(
            _(
                "Checked: a value missing from the table is an error, unless"
                " the field has a default value.<br>"
                "Unchecked: a value missing from the table is kept unchanged."
            )
        )
        table_layout.addWidget(self.chkError)

        self.tblEntries = QTableWidget(0, 2, self.grpTable)
        self.tblEntries.setHorizontalHeaderLabels([_("Match"), _("Replacement")])
        self.tblEntries.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.tblEntries.verticalHeader().setVisible(False)
        self.tblEntries.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        table_layout.addWidget(self.tblEntries, 1)

        self.btnEntryAdd = _tool_button(self.grpTable, _("Add an entry"))
        self.btnEntryRemove = _tool_button(
            self.grpTable, _("Remove the selected entries")
        )
        table_layout.addLayout(_button_row(self.btnEntryAdd, self.btnEntryRemove))

        self.lblStatus = QLabel(self.grpTable)
        self.lblStatus.setWordWrap(True)
        table_layout.addWidget(self.lblStatus)

        body.addWidget(self.grpTable, 2)

        self.buttonBox = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            dialog,
        )
        layout.addWidget(self.buttonBox)
