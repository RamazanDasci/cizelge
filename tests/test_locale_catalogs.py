from __future__ import annotations

import json
import unittest
from pathlib import Path

from timetable.i18n.catalog import PROJECT_LOCALE_CODES


ROOT = Path(__file__).resolve().parents[1]
LOCALES = ROOT / "timetable" / "i18n" / "locales"


class LocaleCatalogTests(unittest.TestCase):
    def test_all_locales_have_same_keys(self) -> None:
        catalogs = {
            code: json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8"))
            for code in PROJECT_LOCALE_CODES
        }
        reference = set(catalogs["en"])
        for code, catalog in catalogs.items():
            self.assertEqual(set(catalog), reference, f"{code} key mismatch")

    def test_non_english_locales_differ_from_en(self) -> None:
        en = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
        probes = ("action.generate", "nav.overview", "day.monday", "editor.subtitle")
        for code in PROJECT_LOCALE_CODES:
            if code in {"en", "tr"}:
                continue
            catalog = json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8"))
            for key in probes:
                self.assertNotEqual(
                    catalog[key],
                    en[key],
                    f"{code}:{key} should not equal English",
                )


if __name__ == "__main__":
    unittest.main()
