"""Tests of the extraction from the patched text."""

import unittest
from unittest import mock

from webster_1913 import langs, tsv
from webster_1913.segment import segment

TEXT = """
STYLE
Style, n. Etym: [L. stilus a style.]

1. An instrument. (e) Etym: [Perhaps fr. Gr. &?; a pillar.]

FRAMPEL
Fram"pel, a. Etym: [Also written frampul.] Etym: [Cf. W. fframfol
passionate.]

Defn: Peevish.

BASSO
Bas"so, n. Etym: [It., fr. LL. bassus.]

Defn: The bass. Basso continuo. Etym: [It., bass continued.] (Mus.)

BLAZE
Blaze, n.

1. A stream of gas. [Obs.]

2. A white spot. [Cf. D. bles.]

DUMPY
Dump"y, a. Etym: [

1. From Dump a piece.

2. From Dump sadness.]
""".strip("\n").split("\n")


class Extraction(unittest.TestCase):
    def test_kinds(self):
        rows = [
            ["BLAZE", "1", "sense", "Cf. D. bles."],
            ["STYLE", "1", "note", "L. stilus a style."],
        ]
        with mock.patch.object(tsv, "read_data", lambda _: rows[:1]):
            found = tsv.collect(TEXT)
        with mock.patch.object(tsv, "read_data", lambda _: rows):
            self.assertEqual(tsv.collect(TEXT)[0][2], "note")
        self.assertEqual(
            [(form, kind, text) for _, form, kind, text in found],
            [
                ("style", "entry", "L. stilus a style."),
                ("style", "sense", "Perhaps fr. Gr. &?; a pillar."),
                ("frampel", "note", "Also written frampul."),
                ("frampel", "entry", "Cf. W. fframfol passionate."),
                ("basso", "entry", "It., fr. LL. bassus."),
                ("basso", "phrase", "It., bass continued."),
                ("blaze", "sense", "Cf. D. bles."),
                ("dumpy", "entry", "1. From Dump a piece. 2. From Dump sadness."),
            ],
        )
        heads, _, _ = tsv.tables(TEXT, found)
        self.assertEqual([h[4] for h in heads][:3], ["style#1 | style#2", "frampel#2", "basso#1"])

    def test_notes(self):
        for text in (
            "Written also favour.",
            "imp. & p. p. Brooched (.",
            "Generally used in the plural.",
        ):
            self.assertTrue(tsv.is_note(text), text)
        for text in "Prov. E. paddy worm-eaten.", "Written also dare, fr. F. dard.", "L.":
            self.assertFalse(tsv.is_note(text), text)

    def test_greek_letters_count_as_a_form(self):
        segs = [(str(n), r, t) for n, (r, t) in enumerate(segment("Gr. πολύς much. See Poly-."), 1)]
        self.assertEqual(langs.pick(segs, set()), [("1", "origin", "Gr", "explicit", "πολύς much")])


if __name__ == "__main__":
    unittest.main()
