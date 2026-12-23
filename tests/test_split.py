"""Tests of the extraction from the split edition."""

import unittest
from unittest import mock

from webster_1913 import split
from webster_1913.merge import tidy


def extract(text: str, vol: str = "660"):
    texts = {vol: text.strip("\n").split("\n")}
    with mock.patch.object(split, "load_text", lambda v: texts.get(v, [])):
        return split.extract()


class Extract(unittest.TestCase):
    def test_position_spelling_and_etymology(self):
        heads, etyms = extract("""
Previous paragraph.

Pol"y*graph (?), n. [Gr. &?; writing much; poly`s much, many + &?; to
write: cf. F. polygraphe.] 1. An instrument for multiplying copies.
""")
        self.assertEqual([h[:2] for h in heads], [("66000003", "polygraph")])
        text = "Gr. &?; writing much; poly`s much, many + &?; to write: cf. F. polygraphe."
        self.assertEqual(etyms, [("66000003", "1", "polygraph", text)])

    def test_bars_at_the_start_of_wrapped_lines(self):
        heads, etyms = extract("""
||Fa*bel"la (?), n.; pl. Fabellae (-l&?;). [NL., dim. of L. faba a
||bean.] (Anat.) One of the small sesamoid bones.
||
||Ta*ba"nus (?), n. [L., horsefly.] (Zoöl.) A genus of blood sucking
||flies, including the horseflies.
""")
        self.assertEqual([h[1] for h in heads], ["fabella", "tabanus"])
        self.assertEqual([e[3] for e in etyms], ["NL., dim. of L. faba a bean.", "L., horsefly."])

    def test_page_mark_separates_entries_of_one_paragraph(self):
        heads, etyms = extract("""
Ab"bot*ship (&?;), n. [Abbot + - ship.] The state of an abbot. <! p. 2 !>
A"bra (?), n. [Sp., a bay.] A narrow pass.
""")
        self.assertEqual([h[:2] for h in heads], [("66000001", "abbotship"), ("66000001", "abra")])
        self.assertEqual([e[3] for e in etyms], ["Abbot + - ship.", "Sp., a bay."])

    def test_notes_are_not_etymologies(self):
        for note in "[Obs.]", "[Written also cacodyle.]", "[imp. & p. p. Contemned (?).]":
            _, etyms = extract(f'Con*temn" (?), v. t. {note} To view with contempt.')
            self.assertEqual(etyms, [], note)

    def test_etymology_in_a_second_bracket(self):
        _, etyms = extract("""
Who (?), pron. [Possess. whose (?); object. Whom (?).] [OE. who, wha, AS. hw.] 1. Originally, an
interrogative pronoun.
""")
        self.assertEqual(etyms, [("66000001", "1", "who", "OE. who, wha, AS. hw.")])
        # the first one stays if it is an etymology, or if none follows
        _, etyms = extract("Mold (?), n. [OE. molde.] [For spelling, see 2d Mold.] A cast.")
        self.assertEqual([e[3] for e in etyms], ["OE. molde."])
        _, etyms = extract("Vile (?), a. [Comp. Viler (?); superl. Vilest.] [Obs.] Low.")
        self.assertEqual([e[3] for e in etyms], ["Comp. Viler (?); superl. Vilest."])

    def test_etymology_after_a_sense_number(self):
        _, etyms = extract("""
Ar"bor (?), n. [L.] 1. A tree, as distinguished from a shrub.

2. [Cf. F. arbre.] An axle or spindle of a wheel.
""")
        self.assertEqual(
            etyms, [("66000001", "1", "arbor", "L."), ("66000003", "2", "arbor", "Cf. F. arbre.")]
        )


class Characters(unittest.TestCase):
    def test_garbled_volumes(self):
        self.assertEqual(split.fix("Caas (kńs)", "661"), "Caas (käs)")
        self.assertEqual(split.fix("(Zo÷l.)", "661"), "(Zoöl.)")
        self.assertEqual(split.fix("F. fabulositÈ.", "663"), "F. fabulosité.")
        self.assertEqual(split.fix("(p‰rd)", "666"), "(pärd)")

    def test_other_volumes_are_unchanged(self):
        self.assertEqual(split.fix("preëminent", "660"), "preëminent")

    def test_affix_broken_at_a_line_end(self):
        self.assertEqual(tidy("Acaleph + - oid."), "Acaleph + -oid.")

    def test_entities_become_letters_but_holes_remain(self):
        self.assertEqual(tidy("m&umacr;s &?; &radic;84"), "mūs &?; √84")


if __name__ == "__main__":
    unittest.main()
