"""Checks of the generated tables against the source texts. Skipped if either is missing."""

import collections
import re
import unittest

from webster_1913 import sources
from webster_1913.split import fix, norm
from webster_1913.tables import read_table, table_path
from webster_1913.text import load_text

EBOOKS = [*sources.SPLIT, sources.SINGLE]
NEEDED = ("etym", "heads", "segments")
READY = all(sources.path(e).exists() for e in EBOOKS) and all(
    table_path(n).exists() for n in NEEDED
)


@unittest.skipUnless(READY, "needs the source texts and the generated tables")
class Tables(unittest.TestCase):
    def test_segments_join_to_the_etymology(self):
        joined = collections.defaultdict(str)
        for i, _, _, text in read_table("segments"):
            joined[i] += text
        self.assertEqual(joined, {i: x for i, x in read_table("etym")})

    def test_positions_are_lines_of_the_body(self):
        texts = {e: load_text(e) for e in EBOOKS}
        for position, headword, spelling, *_ in read_table("heads"):
            ebook = sources.SINGLE if len(position) == 11 else position[:3]
            lines, n = texts[ebook], int(position[len(ebook) :])
            # the position is the first line of a paragraph
            self.assertIn(lines[n - 2] if n > 1 else "", ("", "||"), position)
            if ebook == sources.SINGLE:
                self.assertTrue(headword.startswith(lines[n - 1]), position)
            else:
                # a page mark can put a headword further down in its paragraph
                end = next(
                    k for k in range(n, len(lines) + 1) if k == len(lines) or lines[k] in ("", "||")
                )
                text = norm(fix(" ".join(lines[n - 1 : end]), ebook))
                # only the first word: a pronunciation may stand between the words
                self.assertIn(norm(re.split(r"; | ", spelling)[0]), text, position)


if __name__ == "__main__":
    unittest.main()
