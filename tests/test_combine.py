"""Tests of the rules for combining the editions."""

import unittest

from webster_1913.align import differences, kind
from webster_1913.combine import DECISIONS, REVIEW, Vocabulary, build, decide, read_decisions

# words on which the editions agree, for the evidence of the rules
AGREED = "limp limp from from blow blew blue bland glad sad mad kind "
AGREED += "glandous glandosa glandosis blandosus"


def combine(a: str, b: str, affixes=frozenset()):
    """Return the combined text and the rules used."""
    vocabulary, items, rules = Vocabulary([AGREED]), [], []
    for p, q, r, s in differences(a, b):
        x, y = a[p:q], b[r:s]
        source, rule, text = decide(kind(x, y), x, y, a[:p], a[q:], vocabulary, affixes)
        items.append(((p, q), (r, s), source, text))
        rules.append((source, rule))
    return build(a, b, items), rules


class Combine(unittest.TestCase):
    def check(self, a, b, expected, *rules):
        self.assertEqual(combine(a, b), (expected, list(rules)))

    def test_greek_and_the_text_around_it(self):
        a = "Gr. &?; writing much; poly`s much, many + &?; to write: cf. F. polygraphe."
        self.check(a, "Gr. polygraphe.", a, ("split", "hole"))

    def test_editions_are_combined_within_one_etymology(self):
        self.check(
            "AS. unws; Gr. &?; wise.",
            "AS. unwis; Gr.",
            "AS. unwis; Gr. &?; wise.",
            ("single", "vowel-lost-split"),
            ("split", "hole"),
        )

    def test_space_lost_before_a_word_of_the_single_file(self):
        self.check("OHG. lhti x", "OHG.lihti x", "OHG. lihti x", ("single", "vowel-lost-split"))

    def test_words_that_break_off(self):
        self.check("Sw. kräfva.", "Sw. kr.", "Sw. kräfva.", ("split", "cut-special"))
        self.check("a limp.", "a lim.", "a limp.", ("split", "cut-known-word"))
        # neither edition is complete, and nothing marks it
        self.check("Icel. ljga.", "Icel. lj.", "Icel. lj&?;ga.", ("inferred", "cut-hole"))

    def test_letters_of_both_editions(self):
        self.check("AS. wrð.", "AS. wraedh.", "AS. wrað.", ("both", "eth-vowel"))
        self.check("AS. wrð.", "AS. wra\\'eb.", "AS. wrað.", ("both", "code-vowel"))
        self.check("AS. ðra.", "AS. th\\'d6ra.", "AS. ð&?;ra.", ("inferred", "code-hole"))
        self.check("Sw. gr?n.", "Sw. grn.", "Sw. gr&?;n.", ("both", "question-mark"))
        self.check("OHG. sk&?;.", "OHG. ski.", "OHG. ski.", ("single", "hole-filled"))

    def test_eth_and_thorn(self):
        self.check("AS. veðja.", "AS. veedhja.", "AS. veðja.", ("split", "eth-thorn"))

    def test_root_numbers(self):
        for b in "x. sq. root269.", "x. *269.", "x. root269.":
            text, rules = combine("x. √269.", b)
            self.assertEqual(text, "x. √269.", b)
            self.assertNotIn(REVIEW, [source for source, _ in rules])
        self.assertEqual(
            combine("sieve. √151a. See", "sieve. sq. root151a. See")[0], "sieve. √151a. See"
        )
        self.assertEqual(combine("a storm.", "a storm. root240.")[0], "a storm. √240.")

    def test_spaces(self):
        self.check("L. a + - form.", "L. a + -form.", "L. a + -form.", ("single", "hyphen"))
        self.check("OE. sad", "OE.sad", "OE. sad", ("split", "space"))
        self.check("See Endo- , and", "See Endo-, and", "See Endo-, and", ("single", "space"))

    def test_prefix_and_its_meaning_are_not_joined(self):
        _, rules = combine("L. in- not", "L. in-not", {"in-"})
        self.assertEqual(rules, [(REVIEW, "space")])

    def test_vowel_of_one_edition_and_ending_of_the_other(self):
        self.check("AS. fftne.", "AS. fift.", "AS. fift&?;ne.", ("both", "cut-vowel"))
        self.check("AS. blðe.", "AS. bli.", "AS. bliðe.", ("both", "cut-vowel"))
        # a misprint: nothing is missing in the split edition
        self.check("L. glandosus.", "L. glandous.", "L. glandous.", (REVIEW, "letter-lost-single"))

    def test_spaces_of_a_longer_text_come_from_its_edition(self):
        a, b = "Poss. whose (?); See", "OE. who, When, See"
        item = [((0, 15), (0, 13), "single", b[:13])]
        self.assertEqual(build(a, b, [*item, ((15, 16), (13, 14), "single", ",")]), b)

    def test_undecided_differences_keep_the_text_of_the_single_file(self):
        self.check("L. zink.", "L. zinc.", "L. zinc.", (REVIEW, "similar"))


class Decisions(unittest.TestCase):
    def test_nothing_is_added_to_the_texts_but_holes(self):
        if not DECISIONS.exists():
            self.skipTest("a table of the analysis is missing")
        for key, (split, _, source, result, reason) in read_decisions().items():
            self.assertIn(source, ("split", "single", "both", "inferred", "scan"), key)
            self.assertNotEqual(reason, "-", key)
            if key[1] == "*":
                self.assertEqual(split, "-", key)
                self.assertIn(source, ("split", "single"), key)
            if source == "inferred":
                self.assertEqual(result.replace("&?;", ""), split.replace("&?;", ""), key)
                self.assertGreater(result.count("&?;"), split.count("&?;"), key)
            elif source == "both":
                self.assertNotEqual(result, "-", key)
            else:
                self.assertEqual(result, "-", key)


if __name__ == "__main__":
    unittest.main()
