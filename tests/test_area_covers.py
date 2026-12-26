import unittest

from editor.preview_scale import area_covers


class AreaCovers(unittest.TestCase):
    def test_no_area_means_redraw(self):
        self.assertFalse(area_covers(None, 0, 0, 100, 100, 1000, 1000))

    def test_view_inside_buffer_with_margin(self):
        self.assertTrue(area_covers((0, 0, 400, 400), 100, 100, 100, 100, 1000, 1000))

    def test_view_near_buffer_edge_needs_redraw(self):
        self.assertFalse(area_covers((0, 0, 400, 400), 295, 100, 100, 100, 1000, 1000))

    def test_sheet_edge_counts_as_covered(self):
        self.assertTrue(area_covers((0, 0, 300, 300), 0, 0, 300, 300, 300, 300))


if __name__ == '__main__':
    unittest.main()
