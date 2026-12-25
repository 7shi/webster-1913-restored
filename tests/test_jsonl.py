import unittest

from webster_1913 import jsonl

TEXT = """
BAT
Bat (, n. Etym: [OE. batte. Gr.

1. A stick. See Bat.

BAT
Bat, v. t. [imp. & p. p. Batted (#); Batted]

Defn: To hit.

COT; COTE
Cot (kt), Cote (, n. Etym: [AS. cot.]

Defn: A hut.
"""
BODY = TEXT.split("\n")
ENTRIES = [
    {
        "head": "BAT",
        "n": 1,
        "pron": [{"word": "Bat", "pron": "(băt)"}],
        "etym": [{"kind": "entry", "text": "OE. batte. Gr. βατ.", "was": "Etym: [OE. batte. Gr."}],
    },
    {"head": "BAT", "n": 2, "forms": [{"word": "Batted", "pron": "(-tĕd)"}]},
    {
        "head": "COT; COTE",
        "n": 1,
        "pron": [{"word": "Cot", "pron": "(kŏt)"}, {"word": "Cote", "pron": "(kōt)"}],
        "etym": [{"kind": "entry", "text": "AS. cot."}],
    },
]


class RestoreTest(unittest.TestCase):
    def test_everything_goes_to_its_place(self):
        text = "\n".join(jsonl.restore(ENTRIES, BODY))
        self.assertIn("Bat (băt), n. Etym: [OE. batte. Gr. βατ.]\n", text)
        self.assertIn("Batted (-tĕd); Batted]", text)
        self.assertIn("Cot (kŏt), Cote (kōt), n. Etym: [AS. cot.]", text)
        self.assertIn("1. A stick. See Bat.", text)

    def test_skip_passes_over_a_word(self):
        forms = [{"word": "Batted", "pron": "(-tĕd)", "skip": 1}]
        entries = [ENTRIES[0], {"head": "BAT", "n": 2, "forms": forms}, ENTRIES[2]]
        self.assertIn("(#); Batted (-tĕd)]", "\n".join(jsonl.restore(entries, BODY)))

    def test_other_headwords_are_refused(self):
        with self.assertRaises(ValueError):
            jsonl.restore(ENTRIES[1:], BODY)

    def test_an_old_text_that_is_not_there_is_an_error(self):
        entry = {"kind": "entry", "text": "x", "was": "[not there]"}
        with self.assertRaisesRegex(ValueError, "BAT 1: not found"):
            jsonl.restore([ENTRIES[0] | {"etym": [entry]}, *ENTRIES[1:]], BODY)


class BeforeTest(unittest.TestCase):
    def test_the_old_text_of_each_etymology(self):
        new = "Hd, n. Etym: [ab cd.] (Bot.) 2. Etym: [ef.] end"
        old = "Hd, n. Etym: [ab (Bot.) 2. Etym: [ef.] end"
        found = [(7, 21), (32, 43)]
        self.assertEqual(jsonl.before(old, new, found), ["Etym: [ab", "Etym: [ef.]"])

    def test_a_change_outside_is_refused(self):
        with self.assertRaises(ValueError):
            jsonl.before("Hd, a. [ab]", "Hd, n. [ab]", [(7, 11)])


class ReleaseTest(unittest.TestCase):
    def test_the_entries(self):
        path = jsonl.OUTPUT / f"{jsonl.NAME}.jsonl"
        if not path.exists():
            self.skipTest("run scripts/build.sh")
        entries = jsonl.load(path)
        names = {(x["head"], x["n"]) for x in entries}
        self.assertEqual(len(names), len(entries))
        for x in entries:
            for etym in x.get("etym", ()):
                for segment in etym.get("segments", ()):
                    for ref in segment.get("refs", ()):
                        for to in ref.get("to", ()):
                            self.assertIn((to["head"], to["n"]), names)


if __name__ == "__main__":
    unittest.main()
