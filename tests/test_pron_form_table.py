"""Tests of finding the forms of the entries in #29765, and of putting their pronunciations in."""

import unittest

from webster_1913 import pron_form_table, pron_forms, pron_table
from webster_1913.pron_table import LEFT_FORM, Word


class Places(unittest.TestCase):
    def found(self, tagged: list[str], lines: list[str]) -> list[tuple]:
        forms = pron_forms.forms(tagged)
        where = pron_form_table.places(forms, tagged, lines)
        return [where[f.line, f.number][1] for f in forms]

    def test_forms_of_an_entry(self):
        tagged = [
            'Es*chew" (?), v. t. [imp. & p. p. Eshewed (?); p. pr. & vb. n. Eshewing (#).] To shun.',
            'E"ther (?), n.; pl. L. Etheria (#), E. Ethers (#). A liquid that is light and volatile.',
        ]
        lines = [
            "ESCHEW",
            'Es*chew", v. t. [imp. & p. p. Eschewed; p. pr. & vb. n.',
            "Eshewing.]",
            "",
            "Defn: To shun.",
            "",
            "ETHER",
            'E"ther, n.; pl. L. Etheria (-Ethers.',
            "",
            "Defn: A liquid that is light and volatile. Ethers are many.",
        ]
        self.assertEqual(
            self.found(tagged, lines),
            [(2, 1, "Eschewed"), (3, 1, "Eshewing"), (8, 1, "Etheria"), (8, 1, "Ethers")],
        )

    def test_a_form_that_is_only_in_the_text(self):
        tagged = ['Scep"tre (?), v. t. [imp. & p. p. Sceptred (#).] To endow with the scepter.']
        lines = ["SCEPTRE", 'Scep"tre, v. t.', "", "Defn: To endow with the scepter. Sceptred."]
        self.assertEqual(self.found(tagged, lines), [None])

    def test_another_spelling(self):
        self.assertTrue(pron_form_table.similar("glased", "glazed"))
        self.assertFalse(pron_form_table.similar("forgotten", "forgot"))
        self.assertFalse(pron_form_table.similar("sceptred", "scepter"))


class Insert(unittest.TestCase):
    def test_what_is_left_of_a_bracket(self):
        for line, expected in (
            ("pl. Regencies (-s. Etym: [F.", "pl. Regencies (x). Etym: [F."),
            ("pl. Fauces (; p. pr.", "pl. Fauces (x); p. pr."),
            ("Fauces ( or Faux (;", "Fauces (x) or Faux (;"),
            ("Fauces (Burnt (p. pr.", "Fauces (x) (Burnt (p. pr."),
            ("Fauces (Sate, archaic); p.", "Fauces (x) (Sate, archaic); p."),
            ("Fauces (kr; p. pr.", "Fauces (x); p. pr."),
            ("Fauces (-Crania (-.", "Fauces (x) Crania (-."),
            ("Fauces (Naut.)", "Fauces (x) (Naut.)"),
        ):
            form = "Regencies" if "Regencies" in line else "Fauces"
            with self.subTest(line):
                self.assertEqual(
                    pron_table.insert(line, form, "(x)", 0, LEFT_FORM),
                    expected,
                )

    def test_lines_that_go_together(self):
        body = [
            "Gyve, v. t. [imp. & p. p. Gyved",
            '(-vd"); p. pr. & vb. n. Gyving',
            "(.] To fetter.",
        ]
        rows = [Word(1, "Gyve", "(a)", 0, False), Word(1, "Gyved", "(b)", 0, True)]
        rows.append(Word(2, "Gyving", "(c)", 0, True))
        changed, size = pron_table.put([*body, ""], [1, 1, 2], rows)
        self.assertEqual(size, {1: 3})
        self.assertEqual(
            changed,
            {1: "Gyve (a), v. t. [imp. & p. p. Gyved (b); p. pr. & vb. n. Gyving (c).] To fetter."},
        )


if __name__ == "__main__":
    unittest.main()
