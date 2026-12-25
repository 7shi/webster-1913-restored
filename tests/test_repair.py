"""Tests of the repair with the tables of data/."""

import re
import unittest
from unittest import mock

from webster_1913 import repair, sources, tables, tsv

TEXT = """
BAT
Bat, n. Etym: [OE. batte. Gr.

1. A stick. Gr.

BAT
Bat, v. t. Etym: [See Bat, n.]
"""
BODY = TEXT.split("\n")
DATA = {
    "editions": [["BAT", "1", "1", "batte. Gr.", "batte. Gr. &?; a b&?;t, Gr. &?;.]"]],
    "hand-fills": [["BAT", "1", "1", "b&?;t", "bāt"]],
    "fills": [["BAT", "1", "1", "2", "&?;", "βα"]],
    "print-corrections": [["BAT", "2", "1", "n.", "v."]],
    "unlabelled": [],
}
TABLES = [
    "editions",
    "fills",
    "hand-fills",
    "pages",
    "print-corrections",
    "print-kept",
    "ocr-kept",
    "pronunciations",
    "pronunciations-forms",
    "unlabelled",
]


class RepairTest(unittest.TestCase):
    def repaired(self, **changes) -> str:
        data = DATA | changes
        with (
            mock.patch.object(repair, "read_data", data.__getitem__),
            mock.patch.object(tsv, "read_data", data.__getitem__),
        ):
            return "\n".join(repair.repaired(BODY))

    def test_all_tables_are_applied(self):
        text = self.repaired()
        self.assertIn("Etym: [OE. batte. Gr. &?; a bāt, Gr. βα.]", text)
        self.assertIn("Bat, v. t. Etym: [See Bat, v.]", text)
        self.assertIn("1. A stick. Gr.\n", text)

    def test_a_piece_that_is_there_twice_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "BAT 1"):
            self.repaired(editions=[["BAT", "1", "1", "Gr.", "Gr. &?;]"]])

    def test_an_entry_that_is_not_there_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "BAT 3"):
            self.repaired(editions=[["BAT", "3", "1", "Gr.", "Gr. &?;]"]])


class DataTest(unittest.TestCase):
    def test_every_row_names_an_entry(self):
        if sources.verify(sources.SINGLE) != "ok":
            self.skipTest("run `fetch`")
        lines = sources.body(sources.path(sources.SINGLE).read_bytes())
        names = {(h, str(n)) for h, n in tsv.numbered(x[0] for x in repair.spans(lines))}
        for name in TABLES:
            k = name == "pages"
            lost = [r for r in tables.read_data(name) if r[k + 1] != "-"]
            lost = [r for r in lost if (r[k], r[k + 1]) not in names]
            self.assertEqual(lost, [], name)

    def test_the_files(self):
        for path in (sources.ROOT / "data").rglob("*.tsv"):
            self.assertLess(path.stat().st_size, 600_000, path)
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"\w#\d", text), path)
            self.assertEqual(len({x.count("\t") for x in text.splitlines()}), 1, path)


if __name__ == "__main__":
    unittest.main()
