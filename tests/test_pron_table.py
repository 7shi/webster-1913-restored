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

    def test_insert(self):
        for line, head, expected in (
            ('Awk"ward, a.', 'Awk"ward', 'Awk"ward (x), a.'),
            ('Crith" (krth), n. (Chem.)', 'Crith"', 'Crith" (x), n. (Chem.)'),
            ('Con"sols ( or , n. pl.', 'Con"sols', 'Con"sols (x), n. pl.'),
            ('E*vade" (v. t. [imp.', 'E*vade"', 'E*vade" (x) v. t. [imp.'),
            ('Ac*cess" (#; 277), n.', 'Ac*cess"', 'Ac*cess" (x), n.'),
            ('in vacuo. --Payn"ize, v. t.', 'Payn"ize', 'in vacuo. --Payn"ize (x), v. t.'),
            ('Clerk"-ale, Clerk", n.', 'Clerk"', 'Clerk"-ale, Clerk" (x), n.'),
        ):
            self.assertEqual(pron_table.insert(line, head, "(x)"), expected)
        with self.assertRaises(ValueError):
            pron_table.insert('Clerk"-ale, n.', 'Clerk"', "(x)")

    def test_follow(self):
        hunks = [(3, ["c", "Ab, n.", "e"], ["c", "new", "Ab, n.", "e"])]
        places = [(1, "A"), (4, "Ab"), (9, "B")]
        self.assertEqual(pron_table.follow(places, hunks), [1, 5, 10])


if __name__ == "__main__":
    unittest.main()
