from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from timetable.domain.export import export_program, to_csv, to_html
from timetable.domain.models import Branch, Lesson, LessonHour, Project, ScheduleItem, Teacher
from timetable.i18n import init_i18n


class ExportTests(unittest.TestCase):
    def setUp(self) -> None:
        init_i18n("tr")
        self.project = Project(name="Okul <1>", days=["monday"])
        self.project.teachers = [Teacher(id="t", name="=HYPERLINK(1)")]
        self.project.branches = [Branch(id="b", name="5-A")]
        self.project.lesson_hours = [LessonHour(id="h", number=1)]
        self.project.lessons = [Lesson(id="l", name="<script>", branch_id="b", teacher_ids=["t"])]
        self.project.result.items = [ScheduleItem(lesson_id="l", day="monday", lesson_hour_id="h")]

    def test_html_escapes_user_text(self) -> None:
        page = to_html(self.project)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>", page)
        self.assertIn("Okul &lt;1&gt;", page)
        self.assertIn("Pazartesi", page)

    def test_csv_neutralises_formulas(self) -> None:
        lines = to_csv(self.project).splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("'=HYPERLINK(1)", lines[1])

    def test_file_type_follows_extension(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            page = export_program(self.project, Path(folder) / "p.html")
            table = export_program(self.project, Path(folder) / "p.csv")
            self.assertTrue(page.read_text(encoding="utf-8").startswith("<!DOCTYPE html>"))
            self.assertTrue(table.read_bytes().startswith(b"\xef\xbb\xbf"))


if __name__ == "__main__":
    unittest.main()
