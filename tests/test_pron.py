"""Tests of finding the pronunciations in the OCR text."""

import unittest

from webster_1913 import pron
from webster_1913.scan import Word


def line(text: str, n: int = 0) -> list[Word]:
    return [
        Word(t, 100 * k, 50 * n, 100 * k + 90, 50 * n + 30, n)
        for k, t in enumerate(text.split(" "))
    ]


class Pron(unittest.TestCase):
    def test_headwords_with_a_bracket(self):
        lines = [
            'A*gree"a*ble (#), a. [F. agr\u00e9able.] Pleasing.',
            '||Cor`t\u00e8ge" (k?r`t?zh"), n. A train.',
            'Owl"ish, a. Resembling an owl.',
            "2. (Bot.) A plant.",
        ]
        found = [(n, old) for n, _, old in pron.entries(lines)]
        self.assertEqual(found, [(1, "(#)"), (2, '(k?r`t?zh")')])

    def found(self, words: list[Word]) -> list[str]:
        pages = [[] for _ in range(pron.scan.LAST)]
        pages[pron.scan.FIRST] = words
        return [b.text for b in pron.brackets(pages, {"bot"}) if not b.inflected]

    def test_other_brackets_are_left_out(self):
        self.assertEqual(self.found(line("Apse (Sps), n. ; pi. Apses (-sez). [L.]")), ["(Sps),"])
        self.assertEqual(
            self.found(line("Al'tru-ism (al'troo-Tz'm), n. [F. (a word of Comte's), It.]")),
            ["(al'troo-Tz'm),"],
        )
        self.assertEqual(self.found(line("Aloe (Bot.) (a) A plant (Zo'dl.)")), [])

    def test_remarks_are_not_pronunciations(self):
        words = {"horse", "racing", "but"}
        for before, text in (
            ("accessary", "(277),"),
            ("book", "(Horse Racing),"),
            ("agaric", "(Polyporus officinalis)"),
            ("birch", "(B. lenta),"),
            ("accredit", "(one)"),
        ):
            self.assertTrue(pron.remark(before, text, words), text)
        for before, text in (
            ("al", "(51),"),
            ("blight", "(but),"),
            ("lisle", "(111),"),
            ("abash", "(a-bSsh')"),
        ):
            self.assertFalse(pron.remark(before, text, words), text)

    def test_a_bracket_in_two_lines(self):
        words = line("An'dra-nat'o-my (Sn'dra-nSt'o-") + line("my), n. [Gr.]", 1)
        boxes, text = pron.bracket_boxes(words, 1)
        self.assertEqual((len(boxes), text), (2, "(Sn'dra-nSt'o- my),"))

    def test_the_order_of_the_dictionary_decides(self):
        brackets = [
            pron.Bracket(w, 118, 0, t, False)
            for w, t in (
                ("abase", "(a-bas')"),
                ("ment", "(-ment)"),
                ("abash", "(a-bSsh')"),
                ("abasement", "(-ment)"),
            )
        ]
        self.assertEqual(
            pron.match(["abase", "abash", "abasement"], brackets, [set()] * 3), {0: 0, 1: 2, 2: 3}
        )

    def test_the_bracket_of_a_neighbour_is_refused(self):
        lines = [
            "Abduct",
            "",
            'Ab*duct", v. t. To take away.',
            "",
            "Abduction",
            "",
            'Ab*duc"tion (#), n. The act.',
        ]
        around = pron.neighbours(lines, pron.entries(lines))
        self.assertLessEqual({"abduct", "abducted", "abduction"}, around[0])
        for word, r in ("abduct", 0), ("abdnct", 0), ("abductiou", 8 / 9):
            bracket = pron.Bracket(word, 118, 0, "(Sb-dtikt'),", False)
            self.assertAlmostEqual(pron.likeness("abduction", bracket, around[0]), r)


if __name__ == "__main__":
    unittest.main()
