import copy
import tempfile
import unittest
from pathlib import Path
from project import storage
from project.schema import validate
from engine import areas
from engine.world import World
from editor import event_tools as tools


class FreeFrame(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.world = World(self.root, self.p)
        self.m = self.world.map
        self.t = self.m['tile_size']
        self.ev = next(iter(self.world.npcs.sync().values()))[0]
        self.m['events'][:] = [self.ev]
        for key in ('w', 'h', 'ox', 'oy', 'grow'):
            self.ev.pop(key, None)
        for pg in self.ev['pages']:
            pg['trigger'] = 'touch'
            pg['solid'] = False
            pg['movement'] = dict(mode='fixed')
        self.world.npcs.invalidate()

    def test_single_cell_with_frame_becomes_area(self):
        self.assertFalse(areas.is_area(self.ev))
        self.ev['grow'] = [0.5, 0, 0.25, 0]
        self.assertTrue(areas.is_area(self.ev))
        left, top, right, bottom = areas.rect(self.ev, 3, 2, 10)
        self.assertEqual((left, top, right, bottom), (25.0, 20, 42.5, 30))

    def test_plain_events_are_unchanged(self):
        self.assertEqual(areas.rect(self.ev, 3, 2, 10), (30, 20, 40, 30))
        self.assertTrue(areas.covers(self.ev, 3, 2, 3, 2))
        self.assertFalse(areas.covers(self.ev, 3, 2, 4, 2))

    def test_touch_uses_pixels_for_framed_events(self):
        ox, oy = self.world.origin(self.ev)
        t = self.t
        self.ev['grow'] = [0, 0, 0.5, 0]
        inside = self.world.touch_cover(ox + 1, oy, (ox + 1.25) * t, (oy + 0.5) * t)
        outside = self.world.touch_cover(ox + 1, oy, (ox + 1.75) * t, (oy + 0.5) * t)
        self.assertEqual(inside, {self.ev['id']})
        self.assertEqual(outside, set())
        self.ev.pop('grow')
        self.assertEqual(self.world.touch_cover(ox + 1, oy, (ox + 1.25) * t, (oy + 0.5) * t), set())

    def test_validation(self):
        good = [[0.5, 0.25, 0.5, 0.25], [0, 0, 0, 0], [-0.4, 0, -0.4, 0]]
        for frame in good:
            p = copy.deepcopy(self.p)
            e = p['maps'][p['start_map']]['events'][0]
            for key in ('w', 'h', 'ox', 'oy'):
                e.pop(key, None)
            e['grow'] = frame
            validate(p)
        bad = [[0.5], 'x', [True, 0, 0, 0], [float('nan'), 0, 0, 0], [0, 0, 0, 100], [-1, 0, 0, 0], [-0.5, 0, -0.5, 0]]
        for frame in bad:
            p = copy.deepcopy(self.p)
            e = p['maps'][p['start_map']]['events'][0]
            for key in ('w', 'h', 'ox', 'oy'):
                e.pop(key, None)
            e['grow'] = frame
            with self.assertRaises(ValueError):
                validate(p)

    def test_frame_survives_save_and_load(self):
        p = copy.deepcopy(self.p)
        e = p['maps'][p['start_map']]['events'][0]
        e['grow'] = [0.5, 0.25, 0.75, 0.0]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'project.json'
            storage.save(path, p)
            again = storage.load(path, self.root)
        copy_event = next(x for x in again['maps'][again['start_map']]['events'] if x['id'] == e['id'])
        self.assertEqual(copy_event['grow'], [0.5, 0.25, 0.75, 0.0])

    def test_cell_reshape_drops_a_frame_that_became_invalid(self):
        m = self.m
        ev = self.ev
        ev['grow'] = [-0.95, 0, 0, 0]
        tools.reshape(m, ev, ev['x'], ev['y'], 1, 1)
        self.assertNotIn('grow', ev)


if __name__ == '__main__':
    unittest.main()
