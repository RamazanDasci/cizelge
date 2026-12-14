from __future__ import annotations

from PySide6.QtCore import QTime
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
)

from timetable.domain.models import Branch, Lesson, LessonHour, Project, Room, Teacher
from timetable.i18n import tr
from timetable.ui.formatters import ROOM_TYPE_LABELS, room_type_label
from timetable.ui.widgets import StandardComboBox


class BaseEditorDialog(QDialog):
    def __init__(self, title_key: str, parent=None) -> None:
        super().__init__(parent)
        self._title_key = title_key
        self.setWindowTitle(tr(title_key))
        self.setMinimumWidth(500)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(26, 23, 26, 22)
        self.layout.setSpacing(14)
        self.heading = QLabel(tr(title_key))
        self.heading.setObjectName("dialogTitle")
        self.layout.addWidget(self.heading)
        self.subtitle = QLabel(tr("editor.subtitle"))
        self.subtitle.setObjectName("dialogSubtitle")
        self.layout.addWidget(self.subtitle)
        self.form = QFormLayout()
        self.form.setHorizontalSpacing(20)
        self.form.setVerticalSpacing(12)
        self.layout.addLayout(self.form)
        self.layout.addSpacing(4)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self._save_button = buttons.button(QDialogButtonBox.Save)
        self._save_button.setText(tr("action.save"))
        self._cancel_button = buttons.button(QDialogButtonBox.Cancel)
        self._cancel_button.setText(tr("action.cancel"))
        self._cancel_button.setObjectName("secondaryButton")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.layout.addWidget(buttons)

    @staticmethod
    def _text(value: str = "") -> QLineEdit:
        field = QLineEdit()
        field.setText(value)
        return field

    @staticmethod
    def _combo_data_or_text(combo: QComboBox) -> str:
        index = combo.currentIndex()
        if index >= 0 and combo.currentText() == combo.itemText(index):
            return str(combo.itemData(index) or "")
        return combo.currentText().strip()


class TeacherEditorDialog(BaseEditorDialog):
    def __init__(self, value: Teacher | None = None, parent=None) -> None:
        super().__init__("editor.title.teacher", parent)
        self.original = value
        self.code = self._text(value.code if value else "")
        self.code.setPlaceholderText(tr("editor.ph.code_teacher"))
        self.name = self._text(value.name if value else "")
        self.name.setPlaceholderText(tr("editor.ph.name_teacher"))
        self.form.addRow(tr("editor.field.code"), self.code)
        self.form.addRow(tr("editor.field.full_name"), self.name)

    def accept(self) -> None:
        if not self.name.text().strip():
            QMessageBox.warning(
                self,
                tr("msg.missing_info_title"),
                tr("msg.teacher_name_required"),
            )
            return
        super().accept()

    def value(self) -> Teacher:
        return Teacher(
            id=self.original.id if self.original else Teacher().id,
            code=self.code.text().strip(),
            name=self.name.text().strip(),
        )


class BranchEditorDialog(BaseEditorDialog):
    def __init__(self, value: Branch | None = None, parent=None) -> None:
        super().__init__("editor.title.branch", parent)
        self.original = value
        self.name = self._text(value.name if value else "")
        self.name.setPlaceholderText(tr("editor.ph.branch"))
        self.grade_level = self._text(value.grade_level if value else "")
        self.grade_level.setPlaceholderText(tr("editor.ph.grade"))
        self.form.addRow(tr("editor.field.branch_name"), self.name)
        self.form.addRow(tr("editor.field.grade"), self.grade_level)

    def accept(self) -> None:
        if not self.name.text().strip():
            QMessageBox.warning(
                self,
                tr("msg.missing_info_title"),
                tr("msg.branch_name_required"),
            )
            return
        super().accept()

    def value(self) -> Branch:
        return Branch(
            id=self.original.id if self.original else Branch().id,
            name=self.name.text().strip(),
            grade_level=self.grade_level.text().strip(),
        )


class RoomEditorDialog(BaseEditorDialog):
    def __init__(self, value: Room | None = None, parent=None) -> None:
        super().__init__("editor.title.room", parent)
        self.original = value
        self.name = self._text(value.name if value else "")
        self.name.setPlaceholderText(tr("editor.ph.room"))
        self.room_type = StandardComboBox()
        self.room_type.setEditable(True)
        for code, label in ROOM_TYPE_LABELS.items():
            if code:
                self.room_type.addItem(label, code)
        current_type = value.room_type if value else "standard"
        type_index = self.room_type.findData(current_type)
        if type_index >= 0:
            self.room_type.setCurrentIndex(type_index)
        else:
            self.room_type.addItem(room_type_label(current_type), current_type)
            self.room_type.setCurrentIndex(self.room_type.count() - 1)
        self.capacity = QSpinBox()
        self.capacity.setRange(0, 5000)
        self.capacity.setValue(value.capacity if value else 0)
        self.form.addRow(tr("editor.field.room_name"), self.name)
        self.form.addRow(tr("table.room_type"), self.room_type)
        self.form.addRow(tr("table.capacity"), self.capacity)

    def accept(self) -> None:
        if not self.name.text().strip():
            QMessageBox.warning(
                self,
                tr("msg.missing_info_title"),
                tr("msg.room_name_required"),
            )
            return
        super().accept()

    def value(self) -> Room:
        return Room(
            id=self.original.id if self.original else Room().id,
            name=self.name.text().strip(),
            room_type=self._combo_data_or_text(self.room_type) or "standard",
            capacity=self.capacity.value(),
        )


class LessonHourEditorDialog(BaseEditorDialog):
    def __init__(self, value: LessonHour | None = None, parent=None) -> None:
        super().__init__("editor.title.hour", parent)
        self.original = value
        self.number = QSpinBox()
        self.number.setRange(1, 50)
        self.number.setValue(value.number if value else 1)
        self.start_time = QTimeEdit()
        self.start_time.setDisplayFormat("HH:mm")
        self.start_time.setTime(QTime.fromString(value.start_time if value else "08:30", "HH:mm"))
        self.end_time = QTimeEdit()
        self.end_time.setDisplayFormat("HH:mm")
        self.end_time.setTime(QTime.fromString(value.end_time if value else "09:10", "HH:mm"))
        self.form.addRow(tr("editor.field.hour_number"), self.number)
        self.form.addRow(tr("editor.field.start"), self.start_time)
        self.form.addRow(tr("editor.field.end"), self.end_time)

    def accept(self) -> None:
        if self.end_time.time() <= self.start_time.time():
            QMessageBox.warning(
                self,
                tr("msg.invalid_hours_title"),
                tr("msg.invalid_time_range"),
            )
            return
        super().accept()

    def value(self) -> LessonHour:
        return LessonHour(
            id=self.original.id if self.original else LessonHour().id,
            number=self.number.value(),
            start_time=self.start_time.time().toString("HH:mm"),
            end_time=self.end_time.time().toString("HH:mm"),
        )


class LessonEditorDialog(BaseEditorDialog):
    def __init__(self, project: Project, value: Lesson | None = None, parent=None) -> None:
        super().__init__("editor.title.lesson", parent)
        self.project = project
        self.original = value
        self.code = self._text(value.code if value else "")
        self.code.setPlaceholderText(tr("editor.ph.lesson_code"))
        self.name = self._text(value.name if value else "")
        self.name.setPlaceholderText(tr("editor.ph.lesson_name"))
        self.branch = StandardComboBox()
        for branch in project.branches:
            self.branch.addItem(branch.name, branch.id)
        if value:
            index = self.branch.findData(value.branch_id)
            if index >= 0:
                self.branch.setCurrentIndex(index)

        self.teachers = QListWidget()
        self.teachers.setSelectionMode(QListWidget.MultiSelection)
        selected_teacher_ids = set(value.teacher_ids if value else [])
        for teacher in project.teachers:
            item = QListWidgetItem(teacher.name)
            item.setData(256, teacher.id)
            self.teachers.addItem(item)
            item.setSelected(teacher.id in selected_teacher_ids)

        self.weekly_hours = QSpinBox()
        self.weekly_hours.setRange(1, 50)
        self.weekly_hours.setValue(value.weekly_hours if value else 1)
        self.block_pattern = self._text(value.block_pattern if value else "1")
        self.block_pattern.setPlaceholderText(tr("editor.ph.block"))
        self.room_type = StandardComboBox()
        self.room_type.setEditable(True)
        self.room_type.addItem(tr("room_type.unset"), "")
        for room_type in sorted({room.room_type for room in project.rooms if room.room_type}):
            self.room_type.addItem(room_type_label(room_type), room_type)
        selected_room_type = value.room_type if value else ""
        room_index = self.room_type.findData(selected_room_type)
        if room_index >= 0:
            self.room_type.setCurrentIndex(room_index)
        else:
            self.room_type.addItem(
                room_type_label(selected_room_type),
                selected_room_type,
            )
            self.room_type.setCurrentIndex(self.room_type.count() - 1)

        self.form.addRow(tr("editor.field.code"), self.code)
        self.form.addRow(tr("editor.field.lesson_name"), self.name)
        self.form.addRow(tr("table.branch"), self.branch)
        self.form.addRow(tr("editor.field.teachers"), self.teachers)
        self.form.addRow(tr("editor.field.weekly_hours"), self.weekly_hours)
        self.form.addRow(tr("editor.field.block_pattern"), self.block_pattern)
        self.form.addRow(tr("editor.field.required_room"), self.room_type)

    def accept(self) -> None:
        if not self.name.text().strip():
            QMessageBox.warning(
                self,
                tr("msg.missing_info_title"),
                tr("msg.lesson_name_required"),
            )
            return
        if self.branch.currentIndex() < 0:
            QMessageBox.warning(
                self,
                tr("msg.missing_info_title"),
                tr("msg.branch_required"),
            )
            return
        if not self.teachers.selectedItems():
            QMessageBox.warning(
                self,
                tr("msg.missing_info_title"),
                tr("msg.teacher_required"),
            )
            return
        try:
            blocks = [
                int(part.strip())
                for part in self.block_pattern.text().split("+")
                if part.strip()
            ]
        except ValueError:
            blocks = []
        if not blocks or sum(blocks) != self.weekly_hours.value():
            QMessageBox.warning(
                self,
                tr("msg.block_pattern_title"),
                tr("msg.block_pattern_invalid"),
            )
            return
        super().accept()

    def value(self) -> Lesson:
        return Lesson(
            id=self.original.id if self.original else Lesson().id,
            code=self.code.text().strip(),
            name=self.name.text().strip(),
            branch_id=str(self.branch.currentData()),
            teacher_ids=[str(item.data(256)) for item in self.teachers.selectedItems()],
            weekly_hours=self.weekly_hours.value(),
            block_pattern=self.block_pattern.text().strip(),
            room_type=self._combo_data_or_text(self.room_type),
        )
