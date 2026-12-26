import unittest

from editor.preview_scale import fit_scale, FLOOR, LIMIT


class PreviewScale(unittest.TestCase):
    def test_small_sheet_is_enlarged_up_to_limit(self):
        self.assertEqual(fit_scale(100, 100, 800, 600), LIMIT)

    def test_medium_sheet_fits_the_room(self):
        self.assertAlmostEqual(fit_scale(1000, 500, 700, 600), 0.7)

    def test_huge_sheet_is_not_shrunk_below_floor(self):
        self.assertEqual(fit_scale(4096, 2048, 700, 600), FLOOR)

    def test_zero_sizes_are_safe(self):
        self.assertEqual(fit_scale(0, 0, 0, 0), 1.0)


if __name__ == '__main__':
    unittest.main()
