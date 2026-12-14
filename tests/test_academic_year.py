from __future__ import annotations

import unittest

from timetable.domain.academic_year import (
    format_academic_year,
    normalize_academic_year,
    validate_academic_year,
)


class AcademicYearValidationTests(unittest.TestCase):
    def test_normalize_replaces_unicode_dashes(self) -> None:
        self.assertEqual("2026-2027", normalize_academic_year("2026 – 2027"))

    def test_valid_consecutive_years(self) -> None:
        self.assertIsNone(validate_academic_year("2026-2027"))

    def test_rejects_non_consecutive_years(self) -> None:
        error = validate_academic_year("2026-2028")
        self.assertIsNotNone(error)
        self.assertIn("ardışık", error.lower())

    def test_rejects_invalid_characters(self) -> None:
        self.assertIsNotNone(validate_academic_year("2efef26-2027"))

    def test_rejects_single_year(self) -> None:
        self.assertIsNotNone(validate_academic_year("2026"))

    def test_format_academic_year_uses_fallback_on_invalid(self) -> None:
        self.assertEqual("2026-2027", format_academic_year("2026-2028"))


if __name__ == "__main__":
    unittest.main()
