"""Tests of the places in #29765."""

import unittest

from webster_1913 import single
from webster_1913.ranges import cut, search

TEXT = """
ALEHOOF
Ale"hoof`, n. Etym: [AS. h ground
ivy; see [Prior] here.]

Defn: Ground ivy.

ASTYLAR
A*sty"lar, a. Etym: [Gr. (Arch.)

Defn: Without columns.

GROVE
Grove, n. Etym: [AS. graf, fr. grafan to dig.

Defn: See Grave.]
""".strip("\n").split("\n")


class Places(unittest.TestCase):
    def test_places_cut_out_the_etymology(self):
        result, _, places = single.scan(TEXT)
        texts = dict(result)
        self.assertEqual([p[0] for p in places], ["alehoof#1", "astylar#1", "grove#1"])
        for i, _, start, end in places:
            self.assertEqual(" ".join(cut(TEXT, start, end).split()), texts[i])
        self.assertEqual(places[0][2:], ((2, 21), (3, 22)))

    def test_search_across_lines_and_a_stray_label(self):
        start, end = search(TEXT, 2, "AS. h ground ivy;")
        self.assertEqual((start, end), ((2, 21), (3, 4)))
        start, end = search(TEXT, 12, "AS. graf, fr. grafan to dig. See Grave.")
        self.assertEqual(cut(TEXT, start, end)[-10:], "See Grave.")


if __name__ == "__main__":
    unittest.main()
