"""Tests of adopting the answers of the models."""

import unittest

from webster_1913 import adopt


def answers(model, **chosen):
    """chosen: {name: (word, options, answer)}"""
    return {
        f"{name}#1/1": {
            "model": model,
            "items": {"1": ["choice", word, options, "-"]},
            "answers": {"1": answer},
            "unfit": [],
        }
        for name, (word, options, answer) in chosen.items()
    }


class Adopt(unittest.TestCase):
    def test_a_reading_may_only_add(self):
        for text, result, expected in (
            ("sð", "s_ð", True),
            ("ta", "tā_ī", True),
            ("vaduti", "vadůti", True),
            ("Þritig", "þrītig", True),
            ("kauf", "Kauf", False),
            ("canfora", "camfora", False),
            ("smocc", "smoc", False),
            ("sð", "sð", False),
        ):
            self.assertEqual(adopt.adds(text, result), expected, (text, result))

    def test_all_models_must_agree(self):
        options = "sð | sð_ | s_ð"
        a = answers("a", sooth=("sð", options, "s_ð"), oath=("sð", options, "s_ð"))
        b = answers("b", sooth=("sð", options, "s_ð"), oath=("sð", options, "sð_"))
        expected = [("sooth#1", "sð", options.replace("_", "&?;"), "s&?;ð", "a b")]
        self.assertEqual(adopt.adopted([a, b]), expected)

    def test_a_word_that_stands_twice(self):
        options = "sð | s_ð"
        a = answers("a", sooth=("sð", options, "s_ð"))
        a["sooth#1/2"] = answers("a", sooth=("sð", options, "sð"))["sooth#1/1"]
        self.assertEqual(adopt.adopted([a, a]), [])


if __name__ == "__main__":
    unittest.main()
