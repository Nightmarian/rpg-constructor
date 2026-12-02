import unittest
from pathlib import Path
from types import SimpleNamespace
from project import storage
from project.schema import page, validate
from engine.world import World
from engine import areas
from editor import event_tools as tools
from editor.event_area import screen_box


class Anchor(unittest.TestCase):

    def setUp(self):
        self.m = dict(width=10, height=8, events=[dict(id='a', x=3, y=3, pages=[], name='A'), dict(id='b', x=6, y=3, pages=[], name='B')])
        self.a, self.b = self.m['events']

    def test_growing_up_keeps_the_picture_cell(self):
        tools.reshape(self.m, self.a, 3, 1, 1, 3)
        self.assertEqual((self.a['x'], self.a['y']), (3, 3))
        self.assertEqual(self.a['oy'], 2)
        self.assertNotIn('ox', self.a)
        self.assertEqual(areas.bounds(self.a), (3, 1, 1, 3))
        self.assertTrue(areas.covers(self.a, 3, 3, 3, 1))
        self.assertFalse(areas.covers(self.a, 3, 3, 3, 4))
        self.assertEqual(areas.rect(self.a, 3, 3, 128), (384, 128, 512, 512))
        self.assertTrue(tools.occupied(self.m, 3, 1))

    def test_screen_box_follows_the_area(self):
        tools.reshape(self.m, self.a, 3, 1, 1, 3)
        editor = SimpleNamespace(world=SimpleNamespace(map=dict(tile_size=128)), zoom=1.0, cx=0.0, cy=0.0)
        self.assertEqual(screen_box(editor, self.a), (384, 128, 512, 512))

    def test_move_keeps_offsets_and_checks_the_whole_area(self):
        tools.reshape(self.m, self.a, 2, 2, 2, 2)
        tools.move(self.m, self.a, 4, 4)
        self.assertEqual(areas.bounds(self.a), (3, 3, 2, 2))
        tools.move(self.m, self.a, 1, 4)
        self.assertEqual(areas.bounds(self.a), (0, 3, 2, 2))
        for cell in [(0, 4), (4, 0), (10, 4), (7, 4)]:
            with self.assertRaises(ValueError):
                tools.move(self.m, self.a, *cell)
        self.assertEqual(areas.bounds(self.a), (0, 3, 2, 2))

    def test_duplicate_keeps_the_offsets(self):
        tools.reshape(self.m, self.a, 2, 2, 2, 2)
        new = tools.duplicate(self.m, self.a)
        self.assertEqual(areas.bounds(new), (4, 2, 2, 2))
        self.assertEqual((new['x'], new['y']), (5, 3))
        self.assertEqual((new['ox'], new['oy']), (1, 1))


class Touch(unittest.TestCase):

    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.p = storage.load(root / 'assets' / 'demo_project.json', root)
        self.world = World(root, self.p)
        self.ev = self.world.map['events'][0]
        self.world.map['events'][:] = [self.ev]
        self.ev.update(x=2, y=3)
        for key in ('w', 'h', 'ox', 'oy'):
            self.ev.pop(key, None)
        pg = page('t', 'none', 0, [dict(type='switch', flag='t1', operation='on')])
        pg['trigger'] = 'touch'
        self.ev['pages'] = [pg]
        tools.reshape(self.world.map, self.ev, 2, 1, 1, 3)
        self.world.npcs.invalidate()

    def stand(self, cx, cy):
        w = self.world
        t = w.map['tile_size']
        w.flags.clear()
        w.touching.clear()
        w.touch_lock = None
        w.player.x = (cx + 0.5) * t
        w.player.y = (cy + 0.85) * t
        w.update(set(), 0.016, (w.map['width'] * t, w.map['height'] * t), False)
        return bool(w.flags.get('t1'))

    def test_extended_cells_trigger_the_event(self):
        for cell in [(2, 1), (2, 2), (2, 3)]:
            self.assertTrue(self.stand(*cell), cell)
        for cell in [(2, 0), (3, 2), (2, 4)]:
            self.assertFalse(self.stand(*cell), cell)

    def test_validation_of_offsets(self):
        self.world.project['switches'].setdefault('t1', 'Тест')
        validate(self.p)
        saved = dict(self.ev)
        for key, value in [('oy', 3), ('oy', -1), ('oy', 1.0), ('ox', 1), ('y', 1)]:
            self.ev.clear()
            self.ev.update(saved)
            self.ev[key] = value
            with self.assertRaises(ValueError):
                validate(self.p)
