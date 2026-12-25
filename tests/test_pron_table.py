"""Tests of the table of pronunciations and of its patch."""

import unittest

from webster_1913 import pron_table

TAGGED = """Awk"ward (?), a. [Awk + -ward.] 1. Wanting dexterity in the use of the hands.
-- Awk"ward*ly (#), adv.
Awl (?), n. [OE. aul.] A pointed instrument for piercing small holes.
Awl (?), v. t. To pierce with a pointed tool, as leather.
Fal"ness (?), n. See Fullness."""

SINGLE = """AWKWARD
Awk"ward, a. Etym: [Awk + -ward.]

1. Wanting dexterity in the use of the hands.
 -- Awk"ward*ly, adv.

AWL
Awl v. t.

Defn: To pierce with a pointed tool, as leather.

AWL
Awl, n. Etym: [OE. aul.]

Defn: A pointed instrument for piercing small holes.

FULNESS
Ful"ness, n.

Defn: See Fullness."""


class PronTable(unittest.TestCase):
    def test_join(self):
        tagged = TAGGED.split("\n")
        rows = pron_table.pron.entries(tagged)
        self.assertEqual(len(rows), 5)
        found = pron_table.join(rows, tagged, SINGLE.split("\n"))
        self.assertEqual({n: f.line for n, f in found.items()}, {1: 2, 2: 5, 3: 13, 4: 8, 5: 18})
        self.assertEqual(found[5].head, 'Ful"ness')

    def test_join_more(self):
        tagged = [
            "Brahmanic",
            'Brah*man"ic (?), -ic*al (?), Brah*min"ic (?), -ic*al (?), a. Of the Brahmans.',
            "Elk",
            "Elk, Elke (?), n. (Zoöl.) The European wild swan.",
            "Sea kale",
            'Sea" kale` (?). (Bot.) A plant used as a pot herb.',
        ]
        lines = [
            "BRAHMANIC; BRAHMANICAL",
            'Brah*man"ic, -ic*al, Brah*min"ic, -ic*al, a.',
            "",
            "Defn: Of the Brahmans.",
            "",
            "ELK; ELKE",
            "Elk, Elke, n. (Zoöl.)",
            "",
            "Defn: The European wild swan.",
            "",
            "SEA KALE",
            'Sea" kale". (Bot.)',
            "",
            "Defn: A plant used as a pot herb.",
        ]
        rows = pron_table.pron_more.entries(tagged)
        self.assertEqual(len(rows), 6)
        found = pron_table.join_more(rows, tagged, lines, {})
        self.assertEqual(
            {k: (f.line, f.start, f.head) for k, f in found.items()},
            {
                (2, 1): (2, 0, 'Brah*man"ic'),
                (2, 2): (2, 13, "-ic*al"),
                (2, 3): (2, 21, 'Brah*min"ic'),
                (2, 4): (2, 34, "-ic*al"),
                (4, 1): (7, 5, "Elke"),
                (6, 1): (12, 0, 'Sea" kale"'),
            },
        )

    def test_insert(self):
        for line, head, expected in (
            ('Awk"ward, a.', 'Awk"ward', 'Awk"ward (x), a.'),
            ('Crith" (krth), n. (Chem.)', 'Crith"', 'Crith" (x), n. (Chem.)'),
            ('Con"sols ( or , n. pl.', 'Con"sols', 'Con"sols (x), n. pl.'),
            ('E*vade" (v. t. [imp.', 'E*vade"', 'E*vade" (x) v. t. [imp.'),
            ('Ac*cess" (#; 277), n.', 'Ac*cess"', 'Ac*cess" (x), n.'),
            ('in vacuo. --Payn"ize, v. t.', 'Payn"ize', 'in vacuo. --Payn"ize (x), v. t.'),
            ('Clerk"-ale, Clerk", n.', 'Clerk"', 'Clerk"-ale, Clerk" (x), n.'),
            ("Lent lily (Bot.),", "Lent lily", "Lent lily (x) (Bot.),"),
            ('Sea" kale". (Bot.)', 'Sea" kale"', 'Sea" kale" (x). (Bot.)'),
            ('Fus"ti*lug` (, Fus"ti*lugs`, n.', 'Fus"ti*lug`', 'Fus"ti*lug` (x), Fus"ti*lugs`, n.'),
            ('A*mo"ni*ac ([or] Gum` , n.', 'A*mo"ni*ac', 'A*mo"ni*ac (x) [or] Gum` , n.'),
            ("form (. Etym: [See Form, n.]", "form", "form (x). Etym: [See Form, n.]"),
            ('Blink" beer` (', 'Blink" beer`', 'Blink" beer` (x)'),
            ('Com"port (, formerly , n.', 'Com"port', 'Com"port (x), n.'),
        ):
            self.assertEqual(pron_table.insert(line, head, "(x)"), expected)
        self.assertEqual(
            pron_table.insert('A"ic, -ic*al (y), B"ic, -ic*al, a.', "-ic*al", "(x)", 1),
            'A"ic, -ic*al (y), B"ic, -ic*al (x), a.',
        )
        with self.assertRaises(ValueError):
            pron_table.insert('Clerk"-ale, n.', 'Clerk"', "(x)")

    def test_join_more_in_another_order(self):
        text = " A white crystalline substance got from the juice of a plant."
        other = [f"B{c}, n. Something quite different from the word before it." for c in "abcdefgh"]
        tagged = [f"Alkaloid (?), Alkaloidal (?), a.{text}"]
        rows = pron_table.pron_more.entries(["Alkaloid", *tagged])
        lines = [x for o in other for x in ("", "B", o)] + [
            "",
            "ALKALOIDAL",
            f"Alkaloidal, Alkaloid, a.{text}",
        ]
        found = pron_table.join_more(rows, ["Alkaloid", *tagged], lines, {})
        self.assertEqual(
            {k: (f.line, f.start) for k, f in found.items()}, {(2, 1): (27, 12), (2, 2): (27, 0)}
        )

    def test_a_bracket_that_runs_on(self):
        after = "obscure before a consonant; 37), definite article."
        self.assertTrue(pron_table.runs_on("The (the, when emphatic;", "The", after))
        self.assertFalse(pron_table.runs_on("The (the), definite article", "The", after))
        self.assertFalse(pron_table.runs_on('Blink" beer` (', 'Blink" beer`', "(Brewing)"))

    def test_follow(self):
        hunks = [(3, ["c", "Ab, n.", "e"], ["c", "new", "Ab, n.", "e"])]
        places = [(1, "A"), (4, "Ab"), (9, "B")]
        self.assertEqual(pron_table.follow(places, hunks), [1, 5, 10])


if __name__ == "__main__":
    unittest.main()
