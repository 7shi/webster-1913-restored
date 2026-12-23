"""Tests of the extraction from the single-file edition."""

import unittest

from webster_1913 import single


def extract(text: str):
    etyms, where = single.extract(text.strip("\n").split("\n"))
    return etyms, dict(where)


class Extract(unittest.TestCase):
    def test_wrapped_lines(self):
        etyms, where = extract("""
MERE
Mere, n. Etym: [OE. mere, AS. mere mere,
sea.]

Defn: A pool or lake.
""")
        self.assertEqual(etyms, [("mere#1", "OE. mere, AS. mere mere, sea.")])
        self.assertEqual(where, {1: ["mere#1"]})

    def test_unclosed_before_an_abbreviated_field_label(self):
        etyms, _ = extract("""
POLYCHROMY
Pol"y*chro`my, n. Etym: [Poly- + Gr. (Anc. Art.)

Defn: The art of combining different colors.
""")
        self.assertEqual(etyms, [("polychromy#1", "Poly- + Gr.")])

    def test_unclosed_before_a_label_learned_from_a_closed_etymology(self):
        etyms, _ = extract("""
ADIABATIC
Ad`i*a*bat"ic, a. Etym: [Gr.] (Thermodynamics)

Defn: Not giving out or receiving heat.

ENTROPY
En"tro*py, n. Etym: [Gr. (Thermodynamics)

Defn: A certain property of a body.
""")
        self.assertEqual(etyms, [("adiabatic#1", "Gr."), ("entropy#1", "Gr.")])

    def test_bare_brackets(self):
        etyms, _ = extract("""
ACETOL
Ac"e*tol, n.  [Acetic + -ol as in alcohol.] (Chem.)

Defn: Methyl ketol.

ACCLIMATIZE
Ac*cli"ma*tize, v. t. [imp. & p. p. Acclimatized; p. pr. & vb. n.
Acclimatizing.]

Defn: To inure to a climate.
""")
        self.assertEqual(etyms, [("acetol#1", "Acetic + -ol as in alcohol.")])

    def test_bare_note_is_not_an_etymology(self):
        etyms, _ = extract("""
ABAND
A*band", v. t. [Obs.]

Defn: To abandon.
""")
        self.assertEqual(etyms, [])

    def test_etymology_after_a_sense_number(self):
        etyms, where = extract("""
ARBOR
Ar"bor, n. Etym: [L.]

1. (Bot.)

2. Etym: [Cf. F. arbre.] (Mech.)
(a) An axle or spindle of a wheel.
""")
        self.assertEqual(etyms, [("arbor#1", "L."), ("arbor#2", "Cf. F. arbre.")])
        self.assertEqual(where, {1: ["arbor#1"], 6: ["arbor#2"]})

    def test_paragraph_break_with_a_spurious_defn(self):
        etyms, _ = extract("""
GROVE
Grove, n. Etym: [AS. graf, fr. grafan to dig.

Defn: The original sense seems to have been a lane cut through trees.
See Grave, v., and cf. Groove.] A smaller group of trees than a
forest.

IPOMOEA
Ip`o*moe"a, n. Etym: [NL. "Named, according to Linnæus, from Gr.
'i`ps, 'ipo`s, a bindweed [which it is not]

Defn: , and Gray.] (Bot.) A genus of twining plants.
""")
        grove = (
            "AS. graf, fr. grafan to dig. Defn: The original sense seems to have been "
            "a lane cut through trees. See Grave, v., and cf. Groove."
        )
        ipomoea = (
            'NL. "Named, according to Linnæus, from Gr. '
            "'i`ps, 'ipo`s, a bindweed [which it is not] Defn: , and Gray."
        )
        self.assertEqual(etyms, [("grove#1", grove), ("ipomoea#1", ipomoea)])

    def test_note_before_the_etymology(self):
        etyms, _ = extract("""
MERE
Mere, n. Etym: [Written also mar.] Etym: [OE. mere, AS. mere mere.]

Defn: A pool or lake.
""")
        self.assertEqual(etyms, [("mere#1", "OE. mere, AS. mere mere.")])

    def test_equal_etymologies_of_a_spelling_share_an_id(self):
        etyms, where = extract("""
ABACK
A*back", adv. Etym: [AS. on bæc.]

ABACK
A*back", n. Etym: [AS. on bæc.]
""")
        self.assertEqual(etyms, [("aback#1", "AS. on bæc.")])
        self.assertEqual(where, {1: ["aback#1"], 4: ["aback#1"]})


if __name__ == "__main__":
    unittest.main()
