from __future__ import annotations

import unittest

from timetable.domain.bulk_import import (
    BulkImportError,
    merge_bulk_entities,
    parse_bulk_entities,
    parse_bulk_table_rows,
)
from timetable.domain.models import Branch, Project, Teacher


class BulkImportTests(unittest.TestCase):
    def test_tab_separated_teachers_are_parsed_with_header(self) -> None:
        items = parse_bulk_entities(
            "teacher",
            "Kod\tAd Soyad\nMAT01\tAyşe Yılmaz\nTRK01\tMehmet Kaya",
            Project(),
        )
        self.assertEqual(2, len(items))
        self.assertEqual("MAT01", items[0].code)
        self.assertEqual("Ayşe Yılmaz", items[0].name)

    def test_turkish_room_type_is_normalized(self) -> None:
        items = parse_bulk_entities(
            "room",
            "Oda Adı;Oda Türü;Kapasite\nFen Lab;Fen Laboratuvarı;24",
            Project(),
        )
        self.assertEqual("science_lab", items[0].room_type)
        self.assertEqual(24, items[0].capacity)

    def test_lessons_resolve_branch_and_multiple_teacher_codes(self) -> None:
        project = Project()
        branch = Branch(name="9-A")
        first = Teacher(code="MAT01", name="Ayşe Yılmaz")
        second = Teacher(code="MAT02", name="Ali Demir")
        project.branches.append(branch)
        project.teachers.extend([first, second])

        items = parse_bulk_entities(
            "lesson",
            (
                "Kod\tDers Adı\tŞube\tÖğretmen Kodları\tHaftalık Saat\t"
                "Blok Deseni\tOda Türü\n"
                "MAT\tMatematik\t9-A\tMAT01|MAT02\t5\t2+2+1\tStandart"
            ),
            project,
        )

        self.assertEqual(branch.id, items[0].branch_id)
        self.assertEqual([first.id, second.id], items[0].teacher_ids)
        self.assertEqual("standard", items[0].room_type)

    def test_missing_teacher_in_lesson_reports_error(self) -> None:
        project = Project(branches=[Branch(name="9-A")])
        with self.assertRaisesRegex(BulkImportError, "Öğretmen bulunamadı"):
            parse_bulk_entities(
                "lesson",
                "MAT\tMatematik\t9-A\tMAT01\t5\t2+2+1\tStandart",
                project,
            )

    def test_merge_updates_existing_record_without_changing_id(self) -> None:
        existing = Teacher(code="MAT01", name="Eski Ad")
        project = Project(teachers=[existing])
        incoming = parse_bulk_entities(
            "teacher",
            "MAT01\tAyşe Yılmaz",
            project,
        )

        result = merge_bulk_entities(
            project,
            "teacher",
            incoming,
            update_existing=True,
        )

        self.assertEqual(0, result.added)
        self.assertEqual(1, result.updated)
        self.assertEqual(existing.id, project.teachers[0].id)
        self.assertEqual("Ayşe Yılmaz", project.teachers[0].name)

    def test_merge_can_skip_existing_record(self) -> None:
        project = Project(teachers=[Teacher(code="MAT01", name="Eski Ad")])
        incoming = parse_bulk_entities(
            "teacher",
            "MAT01\tYeni Ad",
            project,
        )
        result = merge_bulk_entities(
            project,
            "teacher",
            incoming,
            update_existing=False,
        )
        self.assertEqual(1, result.skipped)
        self.assertEqual("Eski Ad", project.teachers[0].name)

    def test_parse_bulk_table_rows_skips_empty_lines(self) -> None:
        rows = [
            ["MAT01", "Ayşe Yılmaz"],
            ["", ""],
            ["TRK01", "Mehmet Kaya"],
        ]
        items = parse_bulk_table_rows("teacher", rows, Project())
        self.assertEqual(2, len(items))


if __name__ == "__main__":
    unittest.main()
