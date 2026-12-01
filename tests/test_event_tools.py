import unittest
from pathlib import Path
from project import storage
from project.schema import validate
from editor import event_tools as tools

class EventTools(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.m = self.p['maps'][self.p['start_map']]
        self.assertTrue(self.m['events'])
        self.ev = self.m['events'][0]

    def test_copy_is_independent(self):
        new = tools.copy_event(self.ev)
        self.assertNotEqual(new['id'], self.ev['id'])
        self.assertIsNot(new['pages'], self.ev['pages'])
        self.assertEqual(new['pages'], self.ev['pages'])

    def test_name_suffix_is_not_chained(self):
        first = tools.duplicate(self.m, self.ev)
        second = tools.duplicate(self.m, first)
        self.assertEqual(second['name'].count('(копия)'), 1)

    def test_move_to_free_cell(self):
        cell = tools.nearest_free(self.m, 0, 0)
        tools.move(self.m, self.ev, *cell)
        self.assertEqual((self.ev['x'], self.ev['y']), cell)
        tools.move(self.m, self.ev, self.ev['x'], self.ev['y'])

    def test_move_rejects_occupied_and_outside(self):
        other = tools.duplicate(self.m, self.ev)
        before = (self.ev['x'], self.ev['y'])
        with self.assertRaises(ValueError):
            tools.move(self.m, self.ev, other['x'], other['y'])
        with self.assertRaises(ValueError):
            tools.move(self.m, self.ev, -1, 0)
        with self.assertRaises(ValueError):
            tools.move(self.m, self.ev, self.m['width'], 0)
        self.assertEqual((self.ev['x'], self.ev['y']), before)

    def test_nearest_free_is_free_and_inside(self):
        cell = tools.nearest_free(self.m, self.ev['x'], self.ev['y'])
        self.assertNotEqual(cell, (self.ev['x'], self.ev['y']))
        self.assertTrue(tools.inside(self.m, *cell))
        self.assertFalse(tools.occupied(self.m, *cell))

    def test_duplicate_is_valid_project(self):
        count = len(self.m['events'])
        new = tools.duplicate(self.m, self.ev)
        self.assertEqual(len(self.m['events']), count + 1)
        self.assertEqual(len({e['id'] for e in self.m['events']}), count + 1)
        self.assertNotEqual((new['x'], new['y']), (self.ev['x'], self.ev['y']))
        validate(self.p)

    def test_paste_on_occupied_cell_uses_free_neighbour(self):
        clip = tools.copy_event(self.ev)
        new = tools.paste(self.m, clip, self.ev['x'], self.ev['y'])
        self.assertNotEqual((new['x'], new['y']), (self.ev['x'], self.ev['y']))
        other = tools.paste(self.m, clip, self.ev['x'], self.ev['y'])
        self.assertNotEqual(new['id'], other['id'])
        self.assertNotEqual((new['x'], new['y']), (other['x'], other['y']))
        validate(self.p)

    def test_paste_outside_is_clamped(self):
        new = tools.paste(self.m, tools.copy_event(self.ev), -50, 9999)
        self.assertTrue(tools.inside(self.m, new['x'], new['y']))

    def test_full_map(self):
        tiny = dict(width=1, height=1, events=[dict(id='a', x=0, y=0)])
        self.assertIsNone(tools.nearest_free(tiny, 0, 0))
        with self.assertRaises(ValueError):
            tools.paste(tiny, dict(id='b', x=0, y=0, pages=[]), 0, 0)
