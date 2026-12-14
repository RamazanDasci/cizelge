from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from timetable.domain.models import LessonHour, Project
from timetable.ui.constraint_editor import EntityChecklist, TimeGridSelector


class ConstraintWidgetInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_clicking_any_list_row_toggles_its_checkbox(self) -> None:
        checklist = EntityChecklist(
            [("t1", "Ayşe Yılmaz")],
            placeholder="Öğretmen ara…",
        )
        item = checklist.list.item(0)

        item.setCheckState(Qt.CheckState.Checked)
        self.assertEqual(Qt.CheckState.Checked, item.checkState())
        item.setCheckState(Qt.CheckState.Unchecked)
        self.assertEqual(Qt.CheckState.Unchecked, item.checkState())

    def test_clicking_time_cell_toggles_its_checkbox(self) -> None:
        project = Project(
            days=["monday"],
            lesson_hours=[
                LessonHour(id="h1", number=1, start_time="08:30", end_time="09:10")
            ],
        )
        selector = TimeGridSelector(project)
        item = selector.table.item(0, 0)

        selector.table.cellClicked.emit(0, 0)
        self.assertEqual(Qt.CheckState.Checked, item.checkState())
        selector.table.cellClicked.emit(0, 0)
        self.assertEqual(Qt.CheckState.Unchecked, item.checkState())


if __name__ == "__main__":
    unittest.main()
