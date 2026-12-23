"""Tests of the word alignment of the two editions."""

import unittest

from webster_1913.align import differences, kind


class Align(unittest.TestCase):
    def test_ranges(self):
        a, b = "Gr. &?; a stone; AS. std.", "Gr. a stone; AS. stod."
        found = [(a[p:q], b[r:s]) for p, q, r, s in differences(a, b)]
        self.assertEqual(found, [("&?;", ""), ("std", "stod")])

    def test_space_between_equal_words(self):
        self.assertEqual(differences("OE. light, a", "OE.light, a"), [(3, 4, 3, 3)])

    def test_kinds(self):
        cases = {
            ("ðra", "th\\'d6ra"): "code",
            ("bl&?;stmian", "bl"): "hole-in-word",
            ("&?; to write", ""): "hole",
            ("poly`s", ""): "transliteration",
            ("√269", "sq. root269"): "root",
            ("√165", "*165"): "root",
            ("demi- cercle", "demi-cercle"): "spacing",
            ("--", "-"): "punctuation",
            ("þak", "Þak"): "letter-form",
            ("veðja", "veedhja"): "eth-thorn",
            ("haubiþ", "haubip"): "eth-thorn",
            ("þurh", ""): "only-split",
            ("", "hwi"): "only-single",
            ("ljga", "lj"): "single-cut",
            ("std", "stod"): "vowel-lost-split",
            ("sj", "srsj"): "letter-lost-split",
            ("dissociare", "issociare"): "letter-lost-single",
            ("Liniment", "Leniment"): "similar",
        }
        for (a, b), expected in cases.items():
            self.assertEqual(kind(a, b), expected, (a, b))


if __name__ == "__main__":
    unittest.main()
