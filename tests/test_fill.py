"""Tests of filling the open words from the scan."""

import tempfile
import unittest
from pathlib import Path

from webster_1913 import fill
from webster_1913.text import show


def results(text: str, read: str) -> list[tuple[str, str | None, str]]:
    return [(show(a), b, reason) for a, b, reason in fill.taken(text, read)]


class Fill(unittest.TestCase):
    def test_open_words_take_what_is_printed_there(self):
        text = "Gr. &?;, fr. &?; to brake; akin to AS. b&?;g."
        read = "Gr. κλαστός, fr. κλᾶν to break; akin to AS. bēg."
        found = results(text, read)
        self.assertEqual([r[1:] for r in found], [("κλαστός", ""), ("κλᾶν", ""), ("bēg", "")])
        filled = fill.filled(text, {n: r[:2] for n, r in enumerate(found, 1)})
        self.assertEqual(filled, "Gr. κλαστός, fr. κλᾶν to brake; akin to AS. bēg.")

    def test_a_mark_for_each_letter(self):
        self.assertEqual(
            results("Gr. &?;&?;&?; a hair.", "Gr. θρίξ a hair."), [("&?;&?;&?;", "θρίξ", "")]
        )

    def test_hyphens_belong_to_the_word(self):
        text = "Gr. &?; (see Penta-) + &?;, &?;, female."
        read = "Gr. πεντα- (see Penta-) + πτέρυξ, -υγος, female."
        self.assertEqual([r[1] for r in results(text, read)], ["πεντα-", "πτέρυξ", "-υγος"])

    def test_root_numbers(self):
        self.assertEqual(
            results("OE. shoven. &?;. Cf. Sheaf.", "OE. shoven. √160. Cf. Sheaf.")[0][1], "√160"
        )

    def test_known_letters_must_agree(self):
        self.assertTrue(fill.fits("b\ue000g", "bēg"))
        self.assertFalse(fill.fits("b\ue000g", "beorh"))
        self.assertFalse(fill.fits("\ue000", ","))

    def test_illegible_words_are_not_taken(self):
        self.assertEqual(results("Gr. &?; toward.", "Gr. πρ__ toward.")[0][2], "illegible")

    def test_a_result_must_belong_to_its_word(self):
        with self.assertRaises(ValueError):
            fill.filled("AS. b&?;g.", {1: ("&?;", "bēg")})

    def test_the_files_fit_the_etymologies(self):
        if not fill.FILLS.exists():
            self.skipTest("no fills.tsv")
        for i, rows in fill.evidence().items():
            for old, new, reader, image in rows:
                self.assertIn("&?;", old, i)
                self.assertNotIn("&?;", new, i)
                self.assertNotIn("_", new, i)
                self.assertTrue(reader and image.replace(",", "").isdigit(), i)

    def test_pieces_are_replaced_at_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pieces.tsv"
            path.write_text("id\ttext\tresult\na#1\tdoter\tradoter\na#1\tradoter;\tredoter;\n")
            with self.assertRaises(ValueError):  # doter occurs twice
                fill.put_pieces({"a#1": "F. doter, OF. radoter; x"}, path)
            path.write_text(
                "id\ttext\tresult\na#1\tF. doter\tF. radoter\na#1\tradoter;\tredoter;\n"
            )
            self.assertEqual(
                fill.put_pieces({"a#1": "F. doter, OF. radoter; x"}, path),
                {"a#1": "F. radoter, OF. redoter; x"},
            )

    def test_corrections_and_kept_words_are_apart(self):
        kept = {tuple(r[:3]) for r in fill.read_pieces(fill.KEPT)}
        differences = {tuple(r[:3]) for r in fill.read_pieces(fill.DIFFERENCES)}
        self.assertLessEqual(kept, differences)
        self.assertFalse(kept & {tuple(r[:3]) for r in fill.read_pieces(fill.CORRECTIONS)})


if __name__ == "__main__":
    unittest.main()
