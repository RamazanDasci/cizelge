from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from timetable.domain.models import Branch, Lesson, LessonHour, Project, Teacher
from timetable.storage.project_repository import ProjectRepository


class ProjectRepositoryTests(unittest.TestCase):
    def test_round_trip_preserves_domain_data(self) -> None:
        project = Project(name="Test")
        teacher = Teacher(name="Öğretmen")
        branch = Branch(name="5-A")
        project.teachers.append(teacher)
        project.branches.append(branch)
        project.lesson_hours.append(LessonHour(number=1))
        project.lessons.append(
            Lesson(
                name="Matematik",
                branch_id=branch.id,
                teacher_ids=[teacher.id],
                weekly_hours=2,
            )
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "proje.timetable.json"
            ProjectRepository.save(project, path)
            loaded = ProjectRepository.load(path)

        self.assertEqual("Test", loaded.name)
        self.assertEqual("Öğretmen", loaded.teachers[0].name)
        self.assertEqual(2, loaded.lessons[0].weekly_hours)


if __name__ == "__main__":
    unittest.main()
