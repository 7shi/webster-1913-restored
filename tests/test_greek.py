"""Tests of the conversion of transliterated Greek."""

import unittest

from webster_1913.greek import SUSPECTS, convert, find, problems, read_suspects, replace


class Convert(unittest.TestCase):
    def test_examples_of_the_plan(self):
        for word, greek in {
            "poly`s": "πολύς",
            "xanqo`s": "ξανθός",
            "sklhro`s": "σκληρός",
            'a"i^ma': "αἷμα",
            '"rei^n': "ῥεῖν",
            "'odoy`s": "ὀδούς",
            "lagw`s": "λαγώς",
        }.items():
            self.assertEqual(convert(word), greek)
            self.assertEqual(problems(word), [], word)

    def test_iota_subscript_and_diaeresis(self):
        self.assertEqual(convert("'w,o`n"), "ᾠόν")
        self.assertEqual(convert("'archai:ko`s"), "ἀρχαϊκός")
        self.assertEqual(convert("Leyi:`ths"), "Λευΐτης")

    def test_capitals(self):
        self.assertEqual(convert("CHalkhdw`n"), "Χαλκηδών")
        self.assertEqual(convert("PSychh`"), "Ψυχή")

    def test_th_before_a_vowel(self):
        self.assertEqual((convert("thermo`s"), problems("thermo`s")), ("θερμός", ["th"]))
        self.assertEqual(convert("mh`thr"), "μήτηρ")
        self.assertEqual(convert("poih`ths"), "ποιήτης")

    def test_what_has_no_place_in_the_notation(self):
        self.assertIsNone(convert("chordj`"))
        self.assertEqual(problems("chordj`"), ["letters"])


class Problems(unittest.TestCase):
    def test_impossible_words(self):
        for word, name in {
            "gynh": "no-accent",
            "nay`archo`s": "two-accents",
            "e`rgon": "no-breathing",
            "mo^ros": "circumflex",
            "gry`f": "ending",
        }.items():
            self.assertEqual(problems(word), [name], word)

    def test_words_without_an_accent_of_their_own(self):
        for word in ('"o', "'ek", "e'is", '"hmi-', "-genh`s"):
            self.assertEqual(problems(word), [], word)

    def test_suspects_are_known_words(self):
        if not SUSPECTS.exists():
            self.skipTest("a table of the analysis is missing")
        for word, reason in read_suspects().items():
            self.assertIn(reason, ("breathing", "accent", "letters", "joined"))
            self.assertIsNotNone(convert(word), word)


class Find(unittest.TestCase):
    def words(self, text):
        return [text[a:b] for a, b, _ in find(text)]

    def test_words_in_a_text(self):
        self.assertEqual(
            self.words('L. Bacchius pes, Gr. "o Bakchei^os (sc. poy`s foot).'),
            ['"o', "Bakchei^os", "poy`s"],
        )

    def test_quotations_and_other_languages(self):
        self.assertEqual(self.words('Gr. po`ros a horn. "The horns." See Ar. \'itr.'), ["po`ros"])


class Replace(unittest.TestCase):
    def check(self, text, expected):
        self.assertEqual(replace(text)[0], expected)

    def test_text_around_the_greek_stays(self):
        self.check("Gr. &?;; poly`s much + E. -oid.", "Gr. &?;; πολύς much + E. -oid.")

    def test_endings_and_entities(self):
        self.check("Gr. 'ada`mas, -antos; 'a priv.", "Gr. ἀδάμας, -αντος; ἀ priv.")
        self.check("L. &alpha; &?; &amc; Skr. k&rsdot;", "L. α &?; &amc; Skr. kṛ")

    def test_words_outside_the_notation_stay(self):
        for word in ("bak`tron", "mo^ros", "chordj`", "\"a',dhs", "'orqo`sstraight"):
            self.check(f"Gr. {word}, x", f"Gr. {word}, x")


if __name__ == "__main__":
    unittest.main()
