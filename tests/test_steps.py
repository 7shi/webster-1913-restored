"""Tests of the steps after the extraction: comparison, segments, words and links."""

import unittest

from webster_1913 import langs, links, merge
from webster_1913.segment import segment
from webster_1913.text import hide, show


def pick(etymology: str, suffix=frozenset()):
    """Return [(role, language, mark, text)]"""
    segs = [(str(n), role, t) for n, (role, t) in enumerate(segment(hide(etymology)), 1)]
    return [(role, lang, mark, show(t)) for _, role, lang, mark, t in langs.pick(segs, suffix)]


class Status(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(merge.status("L. merus.", "L. merus.", 1), "same")
        self.assertEqual(merge.status("OHG.lihti; sq. root1", "OHG. lihti; &radic;1", 1), "symbols")
        greek = "L. deus; akin to Gr. &?; a god."
        self.assertEqual(merge.status("L. deus; akin to Gr.", greek, 1), "greek")
        self.assertEqual(merge.status("G.", "Of uncertain origin.", 0), "different")


class Segment(unittest.TestCase):
    def check(self, text, expected):
        segs = segment(hide(text))
        self.assertEqual("".join(show(t) for _, t in segs), text)
        self.assertEqual([(role, show(t).strip()) for role, t in segs], expected)

    def test_hole_does_not_end_a_clause(self):
        self.check(
            "Gr. &?; writing much; poly`s much, many + &?; to write: cf. F. polygraphe.",
            [
                ("origin", "Gr. &?; writing much;"),
                ("composition", "poly`s much, many + &?; to write:"),
                ("comparison", "cf. F. polygraphe."),
            ],
        )

    def test_origin_and_plus_in_one_clause(self):
        self.check(
            "OE. tadde toad + poll; akin to D. pol. See Poll.",
            [
                ("composition", "OE. tadde toad + poll;"),
                ("cognate", "akin to D. pol."),
                ("reference", "See Poll."),
            ],
        )

    def test_no_cut_inside_parentheses_or_quotes(self):
        text = 'L. levis (cf. E. Levity; see Light), "so called; cf. F. x."'
        self.check(text, [("origin", text)])

    def test_unclosed_parenthesis_does_not_prevent_cutting(self):
        self.check(
            "L. levis (light. See Light.",
            [("origin", "L. levis (light."), ("reference", "See Light.")],
        )

    def test_cf_first_is_comparison(self):
        self.check("Cf. F. arbre, fr. L. arbor.", [("comparison", "Cf. F. arbre, fr. L. arbor.")])

    def test_cf_with_an_english_headword_is_a_reference(self):
        self.check("AS. x. Cf. Lucid.", [("origin", "AS. x."), ("reference", "Cf. Lucid.")])


class Langs(unittest.TestCase):
    def test_explicit_and_inherited(self):
        self.assertEqual(
            pick("L. contemnere, -temptum; con- + temnere to slight: cf. OF. contemner."),
            [
                ("origin", "L", "explicit", "contemnere, -temptum"),
                ("composition", "L", "inherited", "con-"),
                ("composition", "L", "inherited", "temnere to slight"),
            ],
        )

    def test_word_after_gr_is_not_taken_for_greek(self):
        self.assertEqual(pick("Gr. polygraphe."), [("origin", "Gr", "missing", "polygraphe")])

    def test_greek_marks(self):
        self.assertEqual(pick("Gr. poly`s much."), [("origin", "Gr", "explicit", "poly`s much")])
        self.assertEqual(pick("Gr. &?; to write."), [("origin", "Gr", "missing", "&?; to write")])
        self.assertEqual(
            pick("NL., fr. Gr."),
            [("origin", "NL", "no-form", "-"), ("origin", "Gr", "missing", "-")],
        )

    def test_no_form(self):
        self.assertEqual(pick("L., horsefly."), [("origin", "L", "no-form", "horsefly")])

    def test_only_german_is_taken_from_cognates(self):
        self.assertEqual(
            pick("AS. x; akin to L. levis, G. leicht, Prov. G. liicht."),
            [("cognate", "G", "explicit", "leicht"), ("cognate", "G", "dialect", "liicht")],
        )

    def test_english_components_and_references_get_no_language(self):
        self.assertEqual(pick("Titanium + -ferous. See Bench.", {"-ferous"}), [])

    def test_remarks_are_no_forms(self):
        self.assertEqual(
            pick("L. adjacere; pref. ad- to + the root of jacere to lie."),
            [
                ("origin", "L", "explicit", "adjacere"),
                ("composition", "L", "inherited", "ad- to"),
                ("composition", "L", "inherited", "jacere to lie"),
            ],
        )
        self.assertEqual(
            [x[2:] for x in pick("L. natio, from the same root as.")], [("explicit", "natio")]
        )
        self.assertEqual(
            [x[2:] for x in pick("LL., also, a convent.")], [("no-form", "also, a convent")]
        )


class Links(unittest.TestCase):
    def setUp(self):
        rows = [
            ["66000001", "LIGHT", "light", "n.", "light#1", "That agent in nature."],
            ["66000005", "LIGHT", "light", "a.", "light#2", "Having little weight; not heavy."],
            ["66000009", "LIGHT", "light", "v. t.", "-", "To set fire to."],
            ["66000012", "BENCH", "bench", "n.", "bench#1", "A long seat."],
            ["66000015", "BENCH", "bench", "v. t.", "-", "To furnish with benches."],
            ["66000018", "BLOOD MONEY", "blood money", "-", "-", "Money paid."],
        ]
        self.heads = links.Headwords(rows, {})

    def state(self, text):
        [(_, word, pos, gloss, order)] = links.refs(self.heads, text)
        _, found = links.find(self.heads, word)
        return links.narrow(self.heads, found, pos, gloss, int(order or 0)) if found else None

    def test_states(self):
        self.assertEqual(self.state("See Light."), ("multiple", [0, 1, 2]))
        self.assertEqual(self.state("See Light, n."), ("unique-by-pos", [0]))
        self.assertEqual(self.state("See 2d Light."), ("unique-by-ordinal", [1]))
        self.assertEqual(self.state("See Light not heavy."), ("unique-by-gloss", [1]))
        self.assertEqual(self.state("See Bench."), ("multiple-one-etymology", [3, 4]))
        self.assertEqual(self.state("See Blood money."), ("unique", [5]))
        self.assertIsNone(self.state("See Nothing."))

    def test_no_word(self):
        self.assertEqual(links.refs(self.heads, "See the preceding word."), [])

    def words(self, found):
        return [(x[1], x[2], x[4]) for x in found]

    def test_misprints_ordinals_and_small_letters(self):
        self.assertEqual(
            self.words(links.refs(self.heads, "Srr Light, a.")), [("Light", "a.", None)]
        )
        self.assertEqual(
            self.words(links.refs(self.heads, "See light, Bench.")),
            [("light", "", None), ("Bench", "", None)],
        )
        self.assertEqual(self.words(links.refs(self.heads, "See - ish."))[0][0], "-ish")

    def test_references_in_parentheses(self):
        found = links.asides(self.heads, "L. lux (see Light, n.) + -fer (cf. It. & Sp. luz)")
        self.assertEqual(self.words(found), [("Light", "n.", None)])
        found = links.asides(self.heads, "of the same root (cf. E. Bench)")
        self.assertEqual(self.words(found), [("Bench", "", None)])

    def test_source(self):
        def sources(text):
            return self.words(links.sources(self.heads, text))

        self.assertEqual(sources("From 2d Light not heavy."), [("Light", "", "2")])
        self.assertEqual(sources("A contraction of Bench."), [("Bench", "", None)])
        self.assertEqual(sources("p. p. of Light, v. t."), [("Light", "v. t.", None)])
        # not a language, a person, a word after another language, or a word that is no headword
        for text in (
            "From G. licht.",
            "From Light Brown, a man.",
            "NL., fr. Bench.",
            "From Nothing.",
        ):
            self.assertEqual(sources(text), [], text)

    def test_components_of_other_languages_are_ignored(self):
        self.assertEqual(links.parts(self.heads, "ad + gradi to step"), [])
        words = [x[1] for x in links.parts(self.heads, "Titanium + -ferous.")]
        self.assertEqual(words, ["Titanium", "-ferous"])


if __name__ == "__main__":
    unittest.main()
