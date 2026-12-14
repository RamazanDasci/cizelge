from __future__ import annotations

import unittest

from timetable.domain.project_factory import create_local_project


class LocalProjectFactoryTests(unittest.TestCase):
    def test_local_project_starts_empty(self) -> None:
        project = create_local_project(
            name="Deneme Okulu",
            academic_year="2026-2027",
            days=["monday", "tuesday", "wednesday", "thursday", "friday"],
            hour_count=3,
            start_time="08:30",
            lesson_minutes=40,
            break_minutes=10,
        )

        self.assertEqual([], project.teachers)
        self.assertEqual(3, len(project.lesson_hours))
        self.assertEqual(("08:30", "09:10"), (
            project.lesson_hours[0].start_time,
            project.lesson_hours[0].end_time,
        ))
        self.assertEqual("10:50", project.lesson_hours[-1].end_time)


if __name__ == "__main__":
    unittest.main()
