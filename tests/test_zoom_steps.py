import unittest

from editor.preview_scale import ZOOMS, cap_scale, next_zoom


class Zoom(unittest.TestCase):
    def test_steps_go_up_and_down(self):
        self.assertEqual(next_zoom(1.0, 1), 1.25)
        self.assertEqual(next_zoom(1.0, -1), 0.75)

    def test_between_steps(self):
        self.assertEqual(next_zoom(0.7, 1), 0.75)
        self.assertEqual(next_zoom(0.7, -1), 0.6)

    def test_limits(self):
        self.assertEqual(next_zoom(ZOOMS[-1], 1), ZOOMS[-1])
        self.assertEqual(next_zoom(ZOOMS[0], -1), ZOOMS[0])

    def test_cap_keeps_memory_bounded(self):
        scale = cap_scale(4.0, 4096, 2048)
        self.assertLessEqual(4096 * scale * 2048 * scale, 16000001)
        self.assertEqual(cap_scale(1.0, 100, 100), 1.0)


if __name__ == '__main__':
    unittest.main()
