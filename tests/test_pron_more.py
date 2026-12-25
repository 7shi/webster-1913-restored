import unittest

from webster_1913.pron_more import entries


class Entries(unittest.TestCase):
    def found(self, *lines):
        return [(r.line, r.number, r.head, r.others, r.old) for r in entries(list(lines))]

    def test_a_bracket_for_each_headword(self):
        line = 'Au*ric"u*late (?), Au*ric"u*la`ted (?), a. [See Auricle.]'
        self.assertEqual(
            self.found("Auriculate, Auriculated", "", line),
            [(3, 1, 'Au*ric"u*late', (), "(?)"), (3, 2, 'Au*ric"u*la`ted', (), "(?)")],
        )

    def test_one_bracket_for_all(self):
        self.assertEqual(
            self.found("Alma, Almah", 'Al"ma, Al"mah (#), n. Same as Alme.'),
            [(2, 1, 'Al"mah', ('Al"ma',), "(#)")],
        )

    def test_no_part_of_speech(self):
        line = 'Sea" law"yer (?). (Zoöl.) The gray snapper.'
        self.assertEqual(self.found("Sea lawyer", line), [(2, 1, 'Sea" law"yer', (), "(?)")])

    def test_a_letter_that_counts_the_meanings(self):
        line = 'Ground"sill` (?), Ground plate (a) A timber.'
        self.assertEqual([x[2] for x in self.found("Groundsill", line)], ['Ground"sill`'])

    def test_left_to_pron_places_or_no_headword(self):
        self.assertEqual(self.found("Aaron", 'Aar"on (?), n. A man.'), [])
        self.assertEqual(self.found("Fuller.", "Living creatures put forth (after) nothing."), [])


if __name__ == "__main__":
    unittest.main()
