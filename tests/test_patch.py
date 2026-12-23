"""Tests of the patch: layout, diff, and application."""

import unittest

from webster_1913 import patch, sources
from webster_1913.queue import places

BODY = """
AAM
Aam, n. Etym: [D. aam, fr. LL. ama; cf. L. hama a water bucket, Gr.

Defn: A Dutch and German measure of liquids.

GROVE
Grove, n. Etym: [AS. graf, fr.
grafan to dig.] (Bot.)

Defn: A wood.
""".split("\n")
EDITS = [
    (
        (3, 15),
        (3, len(BODY[2])),
        "D. aam, fr. LL. ama; cf. L. hama a water bucket, Gr. &?; a tub.]",
    ),
    ((8, 17), (9, 14), "AS. grāf, fr. grafan to dig."),
]


def source(body: list[str]) -> bytes:
    lines = ["\ufeffHeader", "*** START OF THIS ***", *body, "*** END OF THIS ***", "Footer", ""]
    lines[3] += "  "  # trailing spaces do not count for the hash, but are kept
    return "\r\n".join(lines).encode("utf-8")


class Patch(unittest.TestCase):
    def setUp(self):
        hunks = patch.rewrite(BODY, EDITS)
        self.after = patch.replaced(BODY, hunks)
        self.text = patch.unified(BODY, hunks, sources.digest(self.after))

    def test_line_breaks_stay_and_long_lines_are_wrapped(self):
        self.assertEqual(
            self.after[2:4],
            ["Aam, n. Etym: [D. aam, fr. LL. ama; cf. L. hama a water bucket, Gr. &?;", "a tub.]"],
        )
        self.assertEqual(
            self.after[8:10], ["Grove, n. Etym: [AS. grāf, fr.", "grafan to dig.] (Bot.)"]
        )
        self.assertEqual(self.after[10:], BODY[9:])

    def test_apply_changes_only_the_etymologies(self):
        before = source(BODY)
        after = patch.patched(before, self.text)
        self.assertEqual(sources.body(after), self.after)
        old, new = before.split(b"\n"), after.split(b"\n")
        self.assertEqual((old[:4], old[-4:]), (new[:4], new[-4:]))
        self.assertTrue(all(line.endswith(b"\r") for line in new[:-1]))

    def test_apply_refuses_other_bodies(self):
        after = patch.patched(source(BODY), self.text)
        with self.assertRaisesRegex(ValueError, "already"):
            patch.patched(after, self.text)
        with self.assertRaisesRegex(ValueError, "not the one"):
            patch.patched(source([*BODY, "x"]), self.text)
        with self.assertRaisesRegex(ValueError, "markers"):
            patch.patched(b"nothing", self.text)

    def test_a_blank_line_inside_an_etymology_goes(self):
        self.assertEqual(patch.lay_out("a b.\n\nDefn: See c.", "a b. See c."), "a b.\nSee c.")

    def test_overlapping_edits_are_refused(self):
        with self.assertRaises(SystemExit):
            patch.rewrite(BODY, [((3, 0), (3, 9), "x"), ((3, 5), (3, 12), "y")])


class Queue(unittest.TestCase):
    def test_places(self):
        text = "AS. hl, cf. G. pl. of x, W. cwm, Gr. &?; a"
        self.assertEqual(
            [(k, text[a:b]) for k, a, b in places(text)], [("hole", "&?;"), ("vowel", "hl")]
        )


if __name__ == "__main__":
    unittest.main()
