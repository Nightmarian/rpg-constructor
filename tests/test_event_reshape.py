import unittest
from engine.areas import bounds
from editor import event_tools as tools

class Reshape(unittest.TestCase):

    def setUp(self):
        self.m = dict(width=10, height=8, events=[dict(id='a', x=2, y=2, pages=[], name='A'), dict(id='b', x=5, y=2, pages=[], name='B')])
        self.a, self.b = self.m['events']

    def test_grow_to_the_left_keeps_the_picture_cell(self):
        tools.reshape(self.m, self.a, 1, 2, 2, 1)
        self.assertEqual(bounds(self.a), (1, 2, 2, 1))
        self.assertEqual((self.a['x'], self.a['y']), (2, 2))
        self.assertEqual(self.a['ox'], 1)
        self.assertTrue(tools.occupied(self.m, 1, 2))
        self.assertTrue(tools.occupied(self.m, 2, 2))

    def test_grow_up_keeps_the_picture_cell(self):
        tools.reshape(self.m, self.a, 2, 1, 1, 2)
        self.assertEqual(bounds(self.a), (2, 1, 1, 2))
        self.assertEqual((self.a['x'], self.a['y']), (2, 2))
        self.assertEqual(self.a['oy'], 1)

    def test_back_to_one_cell_removes_size_and_offsets(self):
        tools.reshape(self.m, self.a, 1, 1, 3, 2)
        tools.reshape(self.m, self.a, 2, 2, 1, 1)
        self.assertEqual(bounds(self.a), (2, 2, 1, 1))
        for key in ('w', 'h', 'ox', 'oy'):
            self.assertNotIn(key, self.a)

    def test_rejects_overlap_outside_picture_and_bad_values(self):
        for args in [(2, 2, 4, 1), (-1, 2, 2, 1), (9, 2, 2, 1), (2, -1, 1, 2), (2, 2, 0, 1), (2, 2, 1.5, 1), (2.0, 2, 1, 1), (0, 0, 65, 1), (3, 2, 1, 1), (2, 3, 1, 2)]:
            with self.assertRaises(ValueError):
                tools.reshape(self.m, self.a, *args)
        self.assertEqual(bounds(self.a), (2, 2, 1, 1))

    def test_resize_keeps_the_area_corner(self):
        tools.resize(self.m, self.a, 2, 3)
        self.assertEqual(bounds(self.a), (2, 2, 2, 3))

    def test_resize_to_one_cell_after_growing_left(self):
        tools.reshape(self.m, self.a, 1, 2, 2, 1)
        tools.resize(self.m, self.a, 1, 1)
        self.assertEqual(bounds(self.a), (2, 2, 1, 1))
        self.assertNotIn('ox', self.a)
