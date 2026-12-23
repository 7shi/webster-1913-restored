"""Tests of loading and of the helpers shared by both editions."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from webster_1913 import sources
from webster_1913.text import hide, load_text, paragraphs, pos_of, show


class LoadText(unittest.TestCase):
    def load(self, header: str) -> list[str]:
        body = '\r\nAGAVE\r\nA*ga"ve, n.  \r\n\r\n'
        data = f"\ufeff{header}*** START OF X ***\r\n{body}*** END OF X ***\r\nfooter\r\n"
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sources, "SOURCES", Path(d)):
            sources.path("660").write_bytes(data.encode("utf-8"))
            return load_text("660")

    def test_lines_do_not_depend_on_the_header(self):
        short, long = self.load("a\r\n"), self.load("a\r\nb\r\nc\r\n")
        self.assertEqual(short, long)
        self.assertEqual(paragraphs(short), [(2, ["AGAVE", 'A*ga"ve, n.'])])


class Helpers(unittest.TestCase):
    def test_last_paragraph_without_a_blank_line(self):
        self.assertEqual(paragraphs(["a", "b", "", "", "c"]), [(1, ["a", "b"]), (5, ["c"])])

    def test_hole_is_one_character_without_a_semicolon(self):
        text = "Gr. &?;&?; to write; cf. F."
        self.assertEqual(hide(text).count(";"), 1)
        self.assertEqual(show(hide(text)), text)

    def test_pos(self):
        self.assertEqual(pos_of('Con*temn" (?), v. t. [imp. & p. p. Contemned (?).]'), "v. t.")
        self.assertEqual(pos_of('A"back`, adv. Etym: [Pref. a- + back; n.]'), "adv.")


if __name__ == "__main__":
    unittest.main()
