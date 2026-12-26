import unittest

from editor.preview_scale import view_box


class ViewBox(unittest.TestCase):
    def test_whole_sheet_when_it_fits(self):
        self.assertEqual(view_box(0, 0, 1000, 800, 0.5, 400, 300), (0, 0, 400, 300))

    def test_only_visible_part_when_zoomed(self):
        left, top, right, bottom = view_box(400, 200, 100, 100, 2.0, 1000, 1000)
        self.assertEqual((left, top), (200, 100))
        self.assertLessEqual(right - left, 55)
        self.assertLessEqual(bottom - top, 55)

    def test_never_empty_or_outside(self):
        box = view_box(99999, 99999, 100, 100, 1.0, 50, 40)
        self.assertEqual(box, (49, 39, 50, 40))

    def test_zero_scale_is_safe(self):
        box = view_box(0, 0, 10, 10, 0, 10, 10)
        self.assertEqual(box[:2], (0, 0))


if __name__ == '__main__':
    unittest.main()
