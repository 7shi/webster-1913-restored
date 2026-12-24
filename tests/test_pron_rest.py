"""Tests of finding pronunciations with the text of GLM-OCR."""

import unittest

from webster_1913.pron_rest import Found, locate, pair, score
from webster_1913.scan import Word

COLUMN = (0, 0, 900, 1000)


def words(*lines: str) -> list[Word]:
    return [
        Word(t, 100 * k, 40 * n, 100 * k + 90, 40 * n + 30, n)
        for n, x in enumerate(lines)
        for k, t in enumerate(x.split(" "))
    ]


def found(head: str, begins: bool = True) -> Found:
    return Found(118, 1, 1, 0, (head,), begins, "(x)")


class PronRest(unittest.TestCase):
    def place(self, page: list[Word], text: str, head: str):
        return locate(page, COLUMN, text, text.index("("), head)

    def test_the_words_around_tell_the_place(self):
        page = words("See the word before.", "Chan'dry (chan'dry), n. A place", "for candles.")
        text = "See the word before.\n\n**Chan'dry** (chán'drý), n. A place for candles."
        self.assertEqual(self.place(page, text, "chandry"), [(100, 40, 190, 70)])

    def test_a_bracket_on_two_lines(self):
        page = words("one two Chan'dry (chan'-", "dry), n. A place", "for candles.")
        text = "one two **Chan'dry** (chán'drý), n. A place for candles."
        self.assertEqual(self.place(page, text, "chandry"), [(300, 0, 390, 30), (0, 40, 90, 70)])

    def test_the_space_of_a_bracket_that_the_ocr_text_has_not(self):
        page = [w for w in words("one Chan'dry (chan'dry), re. A place") if "(" not in w.text]
        text = "one **Chan'dry** (chán'drý), n. A place"
        self.assertEqual(self.place(page, text, "chandry"), [(190, 0, 300, 30)])

    def test_a_misread_headword_and_a_pronunciation_like_it(self):
        page = words("one Xx (fi-brin or fib'rin), a. A place")
        text = "one **Fi'brin** (fī'brin or fǐb'rin), a. A place"
        self.assertEqual(self.place(page, text, "fibrin"), [(200, 0, 490, 30)])

    def test_the_bracket_of_the_word_before_is_left_alone(self):
        page = words("Chan'dly (chan'dly), a. Chan'dry (xx), n. A place")
        text = "**Chan'dly** (chán'dlý), a. **Chan'dry** (chán'drý), n. A place"
        at = text.rindex("(")
        self.assertEqual(locate(page, COLUMN, text, at, "chandry"), [(400, 0, 490, 30)])

    def test_the_part_of_speech_alone(self):
        page = [Word("n.", 400, 40, 430, 70, 1)]
        page += [
            Word(t, 440 + 90 * k, 40, 520 + 90 * k, 70, 1) for k, t in enumerate(["A", "place"])
        ]
        text = "**Fi'brin** (fī'brin), n. A place"
        self.assertEqual(self.place(page, text, "fibrin"), [(0, 40, 400, 70)])

    def test_no_place_if_the_words_are_missing(self):
        page = words("See the word before.", "for candles.")
        text = "See the word before.\n\n**Chan'dry** (chán'drý), n. A place for candles."
        self.assertEqual(self.place(page, text, "chandry"), [])

    def test_another_headword_is_refused(self):
        self.assertEqual(score("stail", found("stair"), {"stair"}), 0)
        self.assertGreater(score("stail", found("stall"), {"stair"}), 1)
        self.assertEqual(score("ill", found("ill", False), set()), 0)

    def test_the_order_of_the_dictionary(self):
        # one of them has to be left out, and `tau` fits less well
        found_ = [found("taunter"), found("taunting"), found("tau", False)]
        pairs = pair(["taunter", "tau", "taunting"], found_, [set()] * 3)
        self.assertEqual(pairs, {0: 0, 2: 1})


if __name__ == "__main__":
    unittest.main()
