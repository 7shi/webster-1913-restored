"""Tests of finding the pronunciations inside the entries."""

import unittest

from webster_1913 import pron
from webster_1913.pron_forms import Form, after_mark, earlier, fit, forms, split
from webster_1913.scan import Word


def words(text: str, line: int = 0) -> list[Word]:
    return [Word(t, 100 * k, 0, 100 * k + 90, 30, line) for k, t in enumerate(text.split())]


class Forms(unittest.TestCase):
    def found(self, line: str) -> list[tuple[str, str]]:
        return [(f.head, f.kind) for f in forms([line])]

    def test_participles(self):
        line = (
            'A*base" (#), v.t. [imp.&p.p. Abased (#); p.pr. & vb. n. Abasing (#).] [F. abaisser.]'
        )
        self.assertEqual(self.found(line), [("Abased", "inflected"), ("Abasing", "inflected")])

    def test_plurals_of_two_languages(self):
        line = 'Nim"bus (?), n.; pl. L. Nimbi (#), E. Nimbuses (#). [L., a rain storm.]'
        self.assertEqual(self.found(line), [("Nimbi", "inflected"), ("Nimbuses", "inflected")])
        line = 'Au*ro"ra (?), n.; pl. E. Auroras (&?;), L. Auroræ (&?;). [L. aurora.]'
        self.assertEqual(self.found(line), [("Auroras", "inflected"), ("Auroræ", "inflected")])

    def test_a_bracket_inside_a_bracket(self):
        line = "Crow (?), v. i. [imp. Crew (#); p. p. Crowed (Crown (kr?n), Obs.); p. pr. Crowing.]"
        self.assertEqual([f.head for f in forms([line])], ["Crew", "Crown"])

    def test_run_on_words_and_terms(self):
        self.assertEqual(
            self.found('That kills fungi. -- Fun`gi*ci"dal (#), n.'), [('Fun`gi*ci"dal', "run-on")]
        )
        self.assertEqual(self.found("Genius loci (&?;) [L.], the genius"), [("loci", "other")])

    def test_what_is_no_pronunciation(self):
        for line in (
            'Lau"ra (?), n. [LL., fr. Gr. (&?;) lane, defile.]',
            "Sail (?), n. (Naut.) A sheet; also (of a windmill) an arm.",
        ):
            with self.subTest(line):
                self.assertEqual(self.found(line), [])

    def test_the_words_of_a_line_differ_in_height(self):
        self.assertTrue(earlier((9, 1, 105, 10), (9, 1, 100, 500)))
        self.assertTrue(earlier((9, 1, 100, 500), (9, 1, 130, 10)))
        self.assertTrue(earlier((9, 1, 900, 500), (9, 2, 100, 10)))

    def test_a_bracket_joined_to_the_word(self):
        self.assertEqual(
            [w.text for w in split(words("pi. Squillae(-e). (x)"))],
            ["pi.", "Squillae", "(-e).", "(x)"],
        )

    def test_the_form_after_a_mark(self):
        self.assertTrue(after_mark(words("t. [imp. & p. p. Bottled (-t'ld) ;"), 6))
        self.assertFalse(after_mark(words("closed. Bot'tled (-t'ld), a."), 2))

    def test_a_misread_form_needs_the_same_mark(self):
        row = Form(1, 1, "Squillæ", "(#)", "inflected", "plural")
        bracket = pron.Bracket("squillds", 1, 1, "(-e).", False)
        around = {"squillas"}
        self.assertGreater(fit(row, bracket, "squillds", "plural!", around), 0)
        self.assertEqual(fit(row, bracket, "squillds", "past!", around), 0)
        head = Form(1, -99, "Squillæ", "(#)", "headword", "")
        self.assertEqual(
            fit(head, bracket._replace(before="squillae"), "squillae", "plural!", set()), 0
        )


if __name__ == "__main__":
    unittest.main()
