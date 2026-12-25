"""Tests of measuring the accents."""

import unittest

from PIL import Image, ImageDraw

from webster_1913.pron_accents import expected, marks, spots, weight


class Accents(unittest.TestCase):
    def picture(self, *widths: int) -> Image.Image:
        """Draw letters with an accent of these widths after each."""
        image = Image.new("L", (40 * len(widths) + 20, 40), 220)
        draw = ImageDraw.Draw(image)
        for k, width in enumerate(widths):
            x = 20 + 40 * k
            draw.rectangle((x, 12, x + 16, 32), fill=20)
            for y in range(14):  # it leans to the right
                draw.line((x + 27 - y // 3, 8 + y, x + 26 - y // 3 + width, 8 + y), fill=20)
        return image

    def test_heavy_and_light(self):
        found = marks(self.picture(2, 4), [42, 82])
        self.assertEqual("".join(weight(m.ink) for m in found), '`"')

    def test_all_must_be_in_their_places(self):
        self.assertEqual(marks(self.picture(2, 4), [42, 82, 122]), [])
        self.assertEqual(marks(self.picture(2, 4), [42, 62]), [])

    def test_where_the_accents_are(self):
        self.assertEqual(expected('(-mōst")'), [18 * (0.55 * 3 + 1.5 + 2)])

    def test_spots(self):
        self.assertEqual(len(spots(self.picture(2, 4), 100)), 4)


if __name__ == "__main__":
    unittest.main()
