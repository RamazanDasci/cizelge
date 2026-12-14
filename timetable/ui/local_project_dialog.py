from __future__ import annotations

from PySide6.QtCore import QTime
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
)

from timetable.domain.academic_year import normalize_academic_year, validate_academic_year
from timetable.domain.models import Project
from timetable.domain.project_factory import create_local_project
from timetable.i18n import tr
from timetable.ui.formatters import day_label


DAY_KEYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


class LocalProjectDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("local.dialog_title"))
        self.setMinimumWidth(610)

        root = QVBoxLayout(self)
        root.setContentsMargins(26, 23, 26, 22)
        root.setSpacing(14)

        title = QLabel(tr("local.title"))
        title.setObjectName("dialogTitle")
        root.addWidget(title)
        subtitle = QLabel(tr("local.subtitle"))
        subtitle.setObjectName("dialogSubtitle")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        project_group = QGroupBox(tr("local.project_group"))
        project_form = QFormLayout(project_group)
        project_form.setHorizontalSpacing(20)
        project_form.setVerticalSpacing(11)
        self.name = QLineEdit(tr("local.default_name"))
        self.name.selectAll()
        self.academic_year = QLineEdit("2026-2027")
        self.academic_year.setPlaceholderText(tr("overview.academic_year_ph"))
        self.academic_year.setToolTip(tr("overview.academic_year_tooltip"))
        project_form.addRow(tr("overview.project_name"), self.name)
        project_form.addRow(tr("overview.academic_year"), self.academic_year)
        root.addWidget(project_group)

        days_group = QGroupBox(tr("local.days_group"))
        days_layout = QGridLayout(days_group)
        self.day_checks: dict[str, QCheckBox] = {}
        for index, key in enumerate(DAY_KEYS):
            checkbox = QCheckBox(day_label(key))
            checkbox.setChecked(index < 5)
            self.day_checks[key] = checkbox
            days_layout.addWidget(checkbox, index // 4, index % 4)
        root.addWidget(days_group)

        hours_group = QGroupBox(tr("local.hours_group"))
        hours_form = QGridLayout(hours_group)
        hours_form.setHorizontalSpacing(14)
        hours_form.setVerticalSpacing(11)
        self.hour_count = QSpinBox()
        self.hour_count.setRange(1, 20)
        self.hour_count.setValue(8)
        self.start_time = QTimeEdit(QTime(8, 30))
        self.start_time.setDisplayFormat("HH:mm")
        self.lesson_minutes = QSpinBox()
        self.lesson_minutes.setRange(20, 120)
        self.lesson_minutes.setValue(40)
        self.lesson_minutes.setSuffix(tr("local.minutes_suffix"))
        self.break_minutes = QSpinBox()
        self.break_minutes.setRange(0, 60)
        self.break_minutes.setValue(10)
        self.break_minutes.setSuffix(tr("local.minutes_suffix"))
        fields = [
            ("local.field.hour_count", self.hour_count),
            ("local.field.start", self.start_time),
            ("local.field.lesson_duration", self.lesson_minutes),
            ("local.field.break", self.break_minutes),
        ]
        for index, (key, widget) in enumerate(fields):
            row, column = divmod(index, 2)
            hours_form.addWidget(QLabel(tr(key)), row, column * 2)
            hours_form.addWidget(widget, row, column * 2 + 1)
        root.addWidget(hours_group)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(tr("local.create_button"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("action.cancel"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setObjectName(
            "secondaryButton"
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def accept(self) -> None:
        if not self.name.text().strip():
            QMessageBox.warning(
                self,
                tr("msg.missing_info_title"),
                tr("msg.project_name_required"),
            )
            return
        if not any(item.isChecked() for item in self.day_checks.values()):
            QMessageBox.warning(
                self,
                tr("msg.missing_info_title"),
                tr("local.min_days_required"),
            )
            return
        year_error = validate_academic_year(self.academic_year.text())
        if year_error:
            QMessageBox.warning(self, tr("msg.invalid_academic_year_title"), year_error)
            self.academic_year.setFocus()
            self.academic_year.selectAll()
            return
        super().accept()

    def project(self) -> Project:
        return create_local_project(
            name=self.name.text().strip(),
            academic_year=normalize_academic_year(self.academic_year.text()),
            days=[key for key, checkbox in self.day_checks.items() if checkbox.isChecked()],
            hour_count=self.hour_count.value(),
            start_time=self.start_time.time().toString("HH:mm"),
            lesson_minutes=self.lesson_minutes.value(),
            break_minutes=self.break_minutes.value(),
        )
