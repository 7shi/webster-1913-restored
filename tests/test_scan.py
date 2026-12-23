"""Tests of comparing transcriptions of the scan with the etymologies."""

import unittest

from webster_1913 import reading, scan
from webster_1913.scan import Word


class Reading(unittest.TestCase):
    def test_open_words_get_what_was_read(self):
        ours = "Gr. &?; writing much; &?;&?;&?; much + sn&?;d: cf. F. polygraphe."
        read = "Gr. πολυγράφος writing much; πολύς much + snōd: cf. F. polygraphe."
        pairs = reading.aligned(ours, read)
        self.assertEqual(
            [b for a, b in pairs if reading.HOLE in a], ["πολυγράφος", "πολύς", "snōd"]
        )
        self.assertEqual(reading.share(pairs), 1)

    def test_another_entry(self):
        pairs = reading.aligned("Poly- + Gr. &?; finger: cf. F. polydactylisme.", "L. varix.")
        self.assertLess(reading.share(pairs), reading.RIGHT_PLACE)

    def test_bracket_among_the_neighbours(self):
        text = (
            "the etymology.] Of use.\nAs-sort', v. t. [imp. & p. p. Assorted.] [F. assortir; à (L. ad)"
            " + sor-\ntir to cast.] 1. To sort. [Obs.]"
        )
        ours = "F. assortir; &?; (L. ad) + sortir to cast."
        self.assertEqual(reading.bracket(text, ours), "F. assortir; à (L. ad) + sortir to cast.")
        self.assertEqual(reading.bracket("no etymology here", ours), "?")


class Scan(unittest.TestCase):
    def test_pages_do_not_go_back(self):
        places = [(0, 5), (1, 90), (2, 6), (3, 6), (4, 2), (5, 7)]
        self.assertEqual(scan.rising(places), [(0, 5), (2, 6), (3, 6), (5, 7)])

    def test_whole_lines_are_joined(self):
        words = [
            Word("Snood", 40, 100, 120, 130, 1),
            Word("[AS.", 300, 100, 360, 130, 1),
            Word("snod.]", 10, 135, 90, 165, 2),
            Word("other", 900, 100, 990, 130, 3),
        ]
        boxes = scan.line_boxes(words)
        found = scan.rectangles(lambda n: boxes, [(7, w) for w in words[1:]])
        self.assertEqual(found, [(7, 10, 100, 360, 165), (7, 900, 100, 990, 130)])


if __name__ == "__main__":
    unittest.main()
