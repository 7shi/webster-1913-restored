"""Tests of the placeholders, of the text made with the values, and of the values taken from a corrected text."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import extract
import fill as build
import placeholder as places

ENTRY = """BAT
Bat (bt), n. Etym: [OE. batte. Gr. &?;, akin to a word that is long,
fr. to beat.

1. A stick (Bot.); a bat.

2. Etym: [Gr. &?;.] A blow. [imp. & p. p. Batted (#); superl. Batting.]
"""
BASE = """BAT
Bat ##P##, n. Etym: [##E##]

1. A stick (Bot.); a bat.

2. Etym: [##E##] A blow. [imp. & p. p. Batted ##P##; superl. Batting.]
"""
SPOKEN = [("BAT", "(băt)"), ("BAT", "(-tĕd)")]
ETYMOLOGIES = [("BAT", "OE. batte. Gr. βα to beat."), ("BAT", "Gr. γα.")]


def fill(spoken=SPOKEN, etymologies=ETYMOLOGIES):
    text = build.fill(BASE, "pronunciation", spoken)
    return build.fill(text, "etymology", etymologies)


class PlacesTest(unittest.TestCase):
    def test_mark(self):
        self.assertEqual(places.mark(ENTRY), BASE)
        for old, new in {
            'Cor*ral" (kr-rl"; Sp. kr-rl"), n.': 'Cor*ral" ##P##, n.',
            "Bat, n. Etym: [ OE. batte. ]": "Bat ##P##, n. Etym: [ ##E## ]",
            # one that is not closed
            "Bat, n. Etym: [OE. batte. (Bot.)": "Bat ##P##, n. Etym: [##E##] (Bot.)",
            "Ox, n.; pl. Oxen (.": "Ox ##P##, n.; pl. Oxen ##P##.",
            "Corona, n.; pl. (-nCoronas": "Corona ##P##, n.; pl. (-nCoronas",
        }.items():
            with self.subTest(old):
                self.assertEqual(places.mark(f"X\n{old}"), f"X\n{new}")

    def test_definitions_are_left_alone(self):
        text = "X\nX ##P##, n.\n\nDefn: A genus, Carex (Sedge), of (a) plants. [Obs.]"
        self.assertEqual(places.mark(text.replace(" ##P##", "")), text)

    def test_a_row_is_for_the_first_place_after_the_row_before(self):
        rows = [("b", "c"), ("a\nb", "a b")]
        self.assertEqual(places.put("X\na b a\nb", rows), "X\na c a b")
        for rows in [("z", "y")], [("b a", "c"), ("a b", "c")]:
            with self.subTest(rows), self.assertRaisesRegex(ValueError, "not after the row before"):
                places.put("X\na b a", rows)


class ValuesTest(unittest.TestCase):
    def test_there_and_back(self):
        text = fill()
        self.assertIn("Bat (băt), n. Etym: [OE. batte. Gr. βα to beat.]", text)
        self.assertIn("Etym: [Gr. γα.] A blow. [imp. & p. p. Batted (-tĕd);", text)
        found = extract.extract(BASE, text)
        self.assertEqual(found, {"pronunciation": SPOKEN, "etymology": ETYMOLOGIES})

    def test_nothing_to_put_in(self):
        text = fill([("BAT", ""), ("BAT", build.UNREAD)])
        self.assertIn("Bat, n.", text)
        self.assertIn("Batted; superl.", text)
        self.assertEqual([x[1] for x in extract.extract(BASE, text)["pronunciation"]], ["", ""])

    def test_the_rows_must_fit(self):
        for rows in SPOKEN[:1], [*SPOKEN, SPOKEN[0]], [("BAT", "(x)"), ("CAT", "(x)")]:
            with self.subTest(rows), self.assertRaises(ValueError):
                fill(rows)

    def test_line_breaks_do_not_matter(self):
        text = fill().replace("A stick (Bot.); a", "A\nstick (Bot.);\na").replace("Bat (", "Bat\n(")
        text = text.replace("βα to", "βα\nto")
        self.assertEqual(extract.extract(BASE, text), extract.extract(BASE, fill()))

    def test_other_changes_are_refused(self):
        for old, new in {
            "A stick": "The stick",
            "A blow": "A (hard) blow",
            "a bat.": "a bat (băt).",
            "\n\n2.": " 2.",
            "(băt)": "băt",
        }.items():
            with self.subTest(new), self.assertRaisesRegex(ValueError, "outside of the places"):
                extract.extract(BASE, fill().replace(old, new, 1))

    def test_what_could_not_be_read_is_kept(self):
        old = [("BAT", "(x)"), ("BAT", "?"), ("CAT", "?"), ("BAT", "?")]
        new = [("BAT", ""), ("BAT", ""), ("CAT", "(y)"), ("BAT", "")]
        kept = [("BAT", ""), ("BAT", "?"), ("CAT", "(y)"), ("BAT", "?")]
        self.assertEqual(extract.keep_unread(new, old), (kept, []))
        self.assertEqual(extract.keep_unread(new[1:], old)[1], ["BAT"])


class BothWaysTest(unittest.TestCase):
    def test_the_text_alone_gives_the_tables_and_they_give_the_text(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            shutil.copytree(ROOT / "scripts", root / "scripts")
            (root / "work").mkdir()

            def run(script, *args):
                command = [sys.executable, str(root / "scripts" / script), *args]
                return subprocess.run(command, check=False, capture_output=True, text=True, encoding="utf-8")

            text, path = build.wrap(fill()), root / "work" / "webster-1913.txt"
            (root / "work" / "placeholder.txt").write_text(BASE, encoding="utf-8")
            path.write_text(text, encoding="utf-8")
            self.assertEqual(run("extract.py").returncode, 0)
            table = (root / "etymology" / "b.tsv").read_text(encoding="utf-8")
            self.assertEqual(table, "head\tetymology\nBAT\tOE. batte. Gr. βα to beat.\nBAT\tGr. γα.\n")
            path.unlink()
            for kind in "pronunciation", "etymology":
                self.assertEqual(run("fill.py", kind).stderr, "")
            self.assertEqual(path.read_text(encoding="utf-8"), text)
            # a correction is neither overwritten nor released before it is in the tables
            path.write_text(text.replace("băt", "bat"), encoding="utf-8")
            self.assertIn("has corrections", run("fill.py", "etymology").stderr)
            self.assertIn("has corrections", run("dist.py").stderr)
            self.assertIn("(bat)", path.read_text(encoding="utf-8"))


class WrapTest(unittest.TestCase):
    def test_each_line_alone(self):
        long = "A" * 60
        text = f"{long} b c d e f g h\nnext line."
        self.assertEqual(build.wrap(text), f"{long} b c d e\nf g h\nnext line.")
        self.assertEqual(build.wrap("A" * 80), "A" * 80)

    def test_only_lines_that_were_full_are_joined(self):
        text = f"\n{'A' * 60} b c d e\nf g h\n(a) next line.\n\n{'B' * 65} c d\n -- e"
        joined = places.unwrap(text)
        self.assertEqual(joined, f"\n{'A' * 60} b c d e f g h\n(a) next line.\n\n{'B' * 65} c d\n -- e")
        self.assertEqual(build.wrap(joined), text)


class EntriesTest(unittest.TestCase):
    def test_split(self):
        text = "Preface.\n\nBAT\nBat, n.\n\nDefn: A stick.\n\nA .-\n\nM.\n\nBAT\nBat, v.\n\nCAT;\nKAT\nCat, n.\n"
        for script in places, build, extract:
            first, entries = script.split(text)
            self.assertEqual([x[0] for x in entries], ["BAT", "BAT", "CAT; KAT"])
            self.assertEqual("".join([first, *(x[1] for x in entries)]), text)

    def test_all_scripts_split_in_the_same_way(self):
        self.assertEqual(places.ENTRY.pattern, build.ENTRY.pattern)
        self.assertEqual(places.ENTRY.pattern, extract.ENTRY.pattern)

    def test_letter(self):
        self.assertEqual([extract.letter(x) for x in ("ÉCLAT", "ÆON", "-LET", "2")], list("eala"))


@unittest.skipUnless(build.TEXT.exists(), "run `make text`")
class DataTest(unittest.TestCase):
    def test_the_tables_and_the_text_say_the_same(self):
        self.assertEqual(build.SEEN.read_text(), build.digest(), "the text has corrections")
        base, text = (x.read_text(encoding="utf-8") for x in (extract.BASE, extract.TEXT))
        for kind, found in extract.extract(base, text).items():
            rows = [(head, "" if x == build.UNREAD else x) for head, x in build.read_rows(kind)]
            self.assertTrue(found == rows, kind)


if __name__ == "__main__":
    unittest.main()
