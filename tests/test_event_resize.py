import unittest
from editor import event_tools as tools

class Resize(unittest.TestCase):

    def setUp(self):
        self.m = dict(width=10, height=8, events=[dict(id='a', x=2, y=2, pages=[], name='A'), dict(id='b', x=5, y=2, pages=[], name='B')])
        self.a, self.b = self.m['events']

    def no_overlap(self):
        for e in self.m['events']:
            self.assertTrue(tools.rect_free(self.m, e['x'], e['y'], *tools.size(e), ignore=e))

    def test_resize_and_back(self):
        tools.resize(self.m, self.a, 3, 2)
        self.assertEqual(tools.size(self.a), (3, 2))
        self.assertTrue(tools.occupied(self.m, 4, 3))
        self.assertTrue(tools.occupied(self.m, 5, 2))
        self.assertFalse(tools.occupied(self.m, 4, 4))
        tools.resize(self.m, self.a, 1, 1)
        self.assertNotIn('w', self.a)
        self.assertNotIn('h', self.a)

    def test_resize_rejects_overlap_outside_and_bad_values(self):
        for dims in [(4, 1), (20, 1), (1, 20), (0, 1), (2.5, 1), (65, 1)]:
            with self.assertRaises(ValueError):
                tools.resize(self.m, self.a, *dims)
        self.assertEqual(tools.size(self.a), (1, 1))

    def test_move_checks_whole_rectangle(self):
        tools.resize(self.m, self.a, 2, 2)
        for cell in [(9, 2), (4, 2), (0, 7)]:
            with self.assertRaises(ValueError):
                tools.move(self.m, self.a, *cell)
        tools.move(self.m, self.a, 3, 4)
        self.assertEqual((self.a['x'], self.a['y']), (3, 4))

    def test_nearest_free_for_area(self):
        cell = tools.nearest_free(self.m, 2, 2, 3, 2)
        self.assertIsNotNone(cell)
        self.assertTrue(tools.rect_free(self.m, cell[0], cell[1], 3, 2))
        self.assertIsNone(tools.nearest_free(self.m, 0, 0, 11, 1))

    def test_duplicate_and_paste_keep_size(self):
        tools.resize(self.m, self.a, 2, 2)
        new = tools.duplicate(self.m, self.a)
        self.assertEqual(tools.size(new), (2, 2))
        pasted = tools.paste(self.m, tools.copy_event(self.a), 0, 0)
        self.assertEqual(tools.size(pasted), (2, 2))
        self.no_overlap()

    def test_parse_size(self):
        self.assertEqual(tools.parse_size('3x2'), (3, 2))
        self.assertEqual(tools.parse_size('3 × 2'), (3, 2))
        self.assertEqual(tools.parse_size('3х2'), (3, 2))
        self.assertEqual(tools.parse_size(' 4,5 '), (4, 5))
        for bad in ['4', 'abc', '3x', '1x2x3', '']:
            with self.assertRaises(ValueError):
                tools.parse_size(bad)
