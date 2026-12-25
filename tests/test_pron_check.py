"""Tests of the checks of the pronunciations that were read."""

import unittest

from webster_1913.pron_check import check, tidy


class PronCheck(unittest.TestCase):
    def test_the_same_thing_is_written_in_the_same_way(self):
        self.assertEqual(tidy("(ăd'ĭp-s\u045e)"), '(ăd"ĭp-sy̆)')
        self.assertEqual(tidy('(lī+-mā"shŭs)'), '(li+-mā"shŭs)')
        self.assertEqual(tidy("(bĭt't'n)"), "(bĭt\"t'n)")
        self.assertEqual(tidy('(-tăl"-jĭk; 277)'), '(-tăl"jĭk; 277)')

    def test_a_hyphen_for_the_rest_of_the_word_stays(self):
        self.assertEqual(tidy('(kount"-)'), '(kount"-)')
        self.assertEqual(tidy('(sā"- or săt"-; 277)'), '(sā"- or săt"-; 277)')
        self.assertEqual(tidy('(prŏs"- o+-sē"le+)'), '(prŏs"o+-sē"le+)')
        self.assertEqual(tidy("(ĭn`-tẽr`-)", True), "(ĭn`tẽr`-)")

    def test_the_weights_as_they_were_read(self):
        read = '(kăb`a+-zŏn")'
        self.assertEqual(check('Cab`e*zon"', read, "-", True), (read, []))
        self.assertEqual(check('Cab"e*zon`', read, "-", True), (read, ["weight"]))
        self.assertEqual(check('Cab"e*zon`', read, "-")[0], '(kăb"a+-zŏn`)')

    def test_the_weight_of_the_accents_is_that_of_the_headword(self):
        self.assertEqual(check('Alms"giv`ing', '(-gĭv"ĭng)', "-"), ("(-gĭv`ĭng)", []))
        self.assertEqual(
            check('Ab`bre*vi*a"tion', '(ăb"rē-vĭ-ā"shŭn)', "-")[0], '(ăb`rē-vĭ-ā"shŭn)'
        )

    def test_headword_of_several_words(self):
        for read in ("(lōch`)", '(sē" lōch`)'):
            self.assertEqual(check('Sea" loach`', read, "-", True), (read, []))

    def test_flags(self):
        for head, read, unsure, flags in (
            ('Ab"bot*ship', '(ăb"bŭt-shĭp)', "-", []),
            ("Pole", "?", "-", ["unread"]),
            ('Vir"id', '(vĭr"ĭd)', "x", ["unsure"]),
            ('La*pid"e*ous', '(lȧ-pĭd"e+-us)', "-", ["vowel"]),
            ('Pter`y*log"ra*phy', '(tĕr"ĭ-lŏg"rȧ-fy)', "-", ["vowel"]),
            ('Re*spond"', "(-_e_n-sy̆)", "-", ["letters"]),
            ('In`cre*ate"', '(ĭn"kre+-a+t)', "-", ["accents"]),
            ('Brun"ion', '(brŭn"yŭn)', "-", []),
            ('Half"-faced`', '(-fāst")', "-", []),
            ("Boor", "(bo͞or)", "-", []),
            ('Cæ"si*ous', '(sē"zĭ-ŭs)', "-", []),
            ('Mil`liard"', '(F. me+"lyȧr"; E. mĭl"lĭ-ärd)', "-", []),
            ("Chaise", "(shāz)", "-", []),
            ('Da*ko"tas', '(då-kō"tȧz)', "-", []),
            ('Hal"li*er', '(hăl"lĭ-ẽr or ha̤l"yẽr; 277)', "-", []),
        ):
            with self.subTest(head):
                self.assertEqual(check(head, read, unsure)[1], flags)


if __name__ == "__main__":
    unittest.main()
