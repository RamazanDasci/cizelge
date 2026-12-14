from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from timetable.domain.models import Project, ScheduleItem
from timetable.domain.schedule_editor import (
    MoveCheck,
    item_at_slot,
    lesson_map,
    move_schedule_item,
    remove_schedule_item,
    validate_move,
)
from timetable.i18n import tr
from timetable.ui.formatters import day_label
from timetable.ui.theme import COLORS


DAY_ROLE = int(Qt.ItemDataRole.UserRole)
ITEM_ROLE = int(Qt.ItemDataRole.UserRole) + 1


class ScheduleGridTable(QTableWidget):
    schedule_changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._project: Project | None = None
        self._view_mode = "branch"
        self._entity_id = ""
        self._pending_item: ScheduleItem | None = None
        self._pending_source: tuple[int, int] | None = None
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(False)
        self.setShowGrid(False)
        self.setWordWrap(True)
        self.verticalHeader().setDefaultSectionSize(52)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.cellClicked.connect(self._on_cell_clicked)
        self.cellEntered.connect(self._on_cell_entered)

    def set_context(self, project: Project, view_mode: str, entity_id: str) -> None:
        self._project = project
        self._view_mode = view_mode
        self._entity_id = entity_id
        self.cancel_move()
        self.reload()

    def cancel_move(self) -> None:
        self._pending_item = None
        self._pending_source = None
        self.reload()

    def has_pending_move(self) -> bool:
        return self._pending_item is not None

    def remove_active_item(self) -> bool:
        if self._project is None:
            return False
        item = self._pending_item
        if item is None:
            current = self.currentItem()
            if current is not None:
                item = current.data(ITEM_ROLE)
        if not isinstance(item, ScheduleItem):
            return False
        remove_schedule_item(self._project, self._project.result, item)
        self.cancel_move()
        self.schedule_changed.emit()
        return True

    def reload(self) -> None:
        if self._project is None:
            return
        project = self._project
        hours = sorted(project.lesson_hours, key=lambda item: item.number)
        self.setRowCount(len(hours))
        self.setColumnCount(len(project.days))
        self.setHorizontalHeaderLabels(
            [day_label(day) for day in project.days]
        )
        self.setVerticalHeaderLabels(
            [
                tr("hour.row", number=hour.number, start=hour.start_time, end=hour.end_time)
                for hour in hours
            ]
        )
        self.verticalHeader().setVisible(True)
        self.clearContents()

        lessons = lesson_map(project)
        teachers = {item.id: item.name for item in project.teachers}
        branches = {item.id: item.name for item in project.branches}
        rooms = {item.id: item.name for item in project.rooms}
        hour_index = {hour.id: index for index, hour in enumerate(hours)}

        for item in project.result.items:
            lesson = lessons.get(item.lesson_id)
            if lesson is None:
                continue
            if self._view_mode == "branch":
                if lesson.branch_id != self._entity_id:
                    continue
            elif self._entity_id not in lesson.teacher_ids:
                continue
            row = hour_index.get(item.lesson_hour_id)
            if row is None:
                continue
            try:
                column = project.days.index(item.day)
            except ValueError:
                continue
            teacher_text = ", ".join(
                teachers.get(teacher_id, "?") for teacher_id in lesson.teacher_ids
            ) or "—"
            branch_text = branches.get(lesson.branch_id, "?") or "—"
            room_text = rooms.get(item.room_id, "") if item.room_id else ""
            lines = [lesson.name or tr("cell.lesson_default"), tr("cell.teacher", names=teacher_text)]
            if self._view_mode == "teacher":
                lines.append(tr("cell.branch", name=branch_text))
            if room_text:
                lines.append(tr("cell.room", name=room_text))
            cell = QTableWidgetItem("\n".join(lines))
            cell.setTextAlignment(
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
            )
            cell.setData(DAY_ROLE, item.day)
            cell.setData(ITEM_ROLE, item)
            if self._pending_item is item:
                cell.setBackground(QColor(COLORS["blue_soft"]))
            self.setItem(row, column, cell)

        if self._pending_item is not None:
            self._apply_move_hints()
        self.resizeRowsToContents()

    def _slot_for_cell(self, row: int, column: int) -> tuple[str, str] | None:
        if self._project is None:
            return None
        try:
            day = self._project.days[column]
        except IndexError:
            return None
        hours = sorted(self._project.lesson_hours, key=lambda item: item.number)
        try:
            hour_id = hours[row].id
        except IndexError:
            return None
        return day, hour_id

    def _check_cell(self, row: int, column: int) -> MoveCheck | None:
        if self._project is None or self._pending_item is None:
            return None
        slot = self._slot_for_cell(row, column)
        if slot is None:
            return None
        day, hour_id = slot
        return validate_move(
            self._project,
            self._project.result,
            self._pending_item,
            target_day=day,
            target_hour_id=hour_id,
            view_mode=self._view_mode,
            entity_id=self._entity_id,
        )

    def _apply_move_hints(self) -> None:
        for row in range(self.rowCount()):
            for column in range(self.columnCount()):
                item_widget = self.item(row, column)
                if item_widget is None:
                    item_widget = QTableWidgetItem("")
                    item_widget.setTextAlignment(
                        Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
                    )
                    self.setItem(row, column, item_widget)
                if self._pending_source == (row, column):
                    item_widget.setBackground(QColor(COLORS["blue_soft"]))
                    item_widget.setToolTip(tr("move.cancel_tip"))
                    continue
                check = self._check_cell(row, column)
                if check is None:
                    continue
                if check.valid:
                    item_widget.setBackground(QColor(COLORS["success_soft"]))
                    item_widget.setToolTip(check.tooltip)
                else:
                    item_widget.setBackground(QColor(COLORS["danger_soft"]))
                    item_widget.setToolTip(check.tooltip)

    def _on_cell_entered(self, row: int, column: int) -> None:
        if self._pending_item is None:
            return
        check = self._check_cell(row, column)
        if check is not None:
            self.setToolTip(check.tooltip)

    def _on_cell_clicked(self, row: int, column: int) -> None:
        if self._project is None:
            return
        project = self._project
        slot = self._slot_for_cell(row, column)
        if slot is None:
            return
        day, hour_id = slot
        cell_item = self.item(row, column)
        cell_schedule_item = (
            cell_item.data(ITEM_ROLE) if cell_item is not None else None
        )

        if self._pending_item is not None:
            if self._pending_source == (row, column):
                self.cancel_move()
                return
            check = validate_move(
                project,
                project.result,
                self._pending_item,
                target_day=day,
                target_hour_id=hour_id,
                view_mode=self._view_mode,
                entity_id=self._entity_id,
            )
            if not check.valid:
                return
            try:
                move_schedule_item(
                    project,
                    project.result,
                    self._pending_item,
                    target_day=day,
                    target_hour_id=hour_id,
                )
            except ValueError:
                return
            self.cancel_move()
            self.schedule_changed.emit()
            return

        if isinstance(cell_schedule_item, ScheduleItem):
            self._pending_item = cell_schedule_item
            self._pending_source = (row, column)
            self.reload()

    def focus_schedule_item(self, item: ScheduleItem) -> None:
        self._pending_item = item
        self._pending_source = None
        for row in range(self.rowCount()):
            for column in range(self.columnCount()):
                cell = self.item(row, column)
                if cell is not None and cell.data(ITEM_ROLE) is item:
                    self._pending_source = (row, column)
                    break
            if self._pending_source is not None:
                break
        self.reload()
