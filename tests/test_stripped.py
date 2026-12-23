"""Tests of the comparison with #673 without its tags."""

import collections
import unittest

from webster_1913 import split, stripped


class Strip(unittest.TestCase):
    def test_tags_codes_and_notes(self):
        text = (
            '<h1>Token</h1>\n<Xpage=1>\n\n<hw>To"ken</hw> <tt>(?)</tt>, <tt>n.</tt> '
            "<ety>[AS. <ets>t\\'becen</ets>; OHG. <ets>zeih<?/</ets>, <ets>&thorn;&umac;</ets>, "
            "Gr. <grk>shmei^on</grk>.]</ety> <def>A sign.</def><-- a note -->"
        )
        found = stripped.strip(text)
        self.assertEqual(
            found, 'Token\n\n\nTo"ken (?), n. [AS. tācen; OHG. zeih&?;, þū, Gr. shmei^on.] A sign.'
        )
        [(_, _, spelling, etymology)] = split.extract(stripped.entries(found))[1]
        self.assertEqual(spelling, "token")
        self.assertEqual(etymology, "AS. tācen; OHG. zeih&?;, þū, Gr. shmei^on.")

    def test_names(self):
        self.assertEqual([stripped.name(x) for x in ("emac", "DELTA", "xyz")], ["ē", "Δ", "\ufffd"])


class Differences(unittest.TestCase):
    def test_rules(self):
        words = collections.Counter({"heel": 5, "of": 9, "pin": 4, "Gr": 9})
        for ours, theirs, expected in (
            ("tacen", "tācen", ("macron", "tācen", [])),
            ("hælan", "hǣlan", ("macron", "hǣlan", [])),
            ("dg", "dāg", ("letter", "dāg", [])),
            # the letters of both copies
            ("mægðhd", "mæg\ue000hād", ("letter", "mægðhād", [])),
            ("ð\ue000ra", "ðǣra", ("filled", "ðǣra", [])),
            ("bh", "bh\ue000", ("hole", "bh\ue000", [])),
            ("heel", "hel", ("known", "heel", [])),
            ("Gr", "gr", ("known", "Gr", [])),
            ("liþus", "lipus", ("known", "liþus", [])),
            # open
            ("haguenée", "haquenée", ("choice", "haguenée", ["haguenée", "haquenée"])),
            ("sð", "s\ue000\ue000", ("choice", "sð", ["sð", "sð\ue000", "s\ue000ð"])),
            ("pin", "pin\ue000", ("known", "pin", [])),
            ("gr\ue000r", "grdr", ("choice", "gr\ue000r", ["grdr", "gr\ue000r"])),
            ("jarnei", "jarnei\ue000", ("choice", "jarnei", ["jarnei", "jarnei\ue000"])),
            # nothing to learn; ý may be a yogh
            ("tacen", "tacen", None),
            ("tācen", "tacen", None),
            ("swaðu", "swa\ue000u", None),
            ("\ue000is", "ýis", None),
            ("tacen", "t\ufffdcen", None),
            ("κηρός", "khros", None),
        ):
            self.assertEqual(stripped.decide(ours, theirs, words), expected, (ours, theirs))

    def test_weak_words_are_confirmed(self):
        for ours, theirs, expected in (
            ("m\ue000nan", "m\ue000nan", True),
            ("behatan", "behātan", True),
            ("f\ue000tr", "f\ue000ir", False),
            ("d\ue000nr", "d\ue000nār", False),
            ("satan", "s\ue000tan", False),
            ("ýond", "ýond", False),
        ):
            self.assertEqual(stripped.confirms(ours, theirs), expected, (ours, theirs))

    def test_words_at_the_same_place(self):
        found = stripped.pairs("AS. tacen a sign, D. teeken", "AS. tācen sign, D. teeken")
        self.assertIn(("tacen", "tācen"), [(a[0], b[0]) for a, b in found])


if __name__ == "__main__":
    unittest.main()
