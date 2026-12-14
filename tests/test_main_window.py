from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from timetable.i18n import init_i18n
from timetable.ui.main_window import MainWindow


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.folder = tempfile.TemporaryDirectory()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, cls.folder.name)
        cls.application = QApplication.instance() or QApplication([])

    @classmethod
    def tearDownClass(cls) -> None:
        cls.folder.cleanup()

    def setUp(self) -> None:
        init_i18n("tr")
        self.window = MainWindow()
        self.window.open_sample_project()

    def tearDown(self) -> None:
        self.window._dirty = False
        self.window.close()
        self.window.deleteLater()

    def assert_shows(self, table, rows: int) -> None:
        self.assertGreater(table.columnCount(), 0)
        self.assertEqual(table.rowCount(), rows)
        if rows:
            self.assertTrue(table.item(0, 0) is not None)
            self.assertTrue(table.horizontalHeaderItem(0).text())

    def test_every_data_table_shows_its_records(self) -> None:
        project = self.window.project
        self.assert_shows(self.window.lesson_table, len(project.lessons))
        self.assert_shows(self.window.teacher_table, len(project.teachers))
        self.assert_shows(self.window.branch_table, len(project.branches))
        self.assert_shows(self.window.hour_table, len(project.lesson_hours))
        self.assert_shows(self.window.room_table, len(project.rooms))
        self.assert_shows(self.window.constraint_table, len(project.constraints))

    def test_sample_is_not_overwritten_by_save(self) -> None:
        self.assertIsNone(self.window.project_path)

    def test_close_asks_before_losing_changes(self) -> None:
        self.window._mark_dirty()
        with mock.patch.object(self.window, "_confirm_project_switch", return_value=False):
            self.assertFalse(self.window.close())


if __name__ == "__main__":
    unittest.main()
