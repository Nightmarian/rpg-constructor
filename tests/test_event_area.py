import tempfile
import unittest
from pathlib import Path
from project import storage
from project.schema import validate
from engine.world import World
from engine.passage import allowed
from engine.zones import object_zones

class AreaEvents(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.world = World(self.root, self.p)
        self.m = self.world.map
        self.t = self.m['tile_size']
        self.ev = next(iter(self.world.npcs.sync().values()))[0]
        self.m['events'][:] = [self.ev]
        self.m['blocked'][:] = []
        self.m['edges'] = []
        self.ox, self.oy = (self.ev['x'], self.ev['y'])
        self.calls = []
        self.world.start = lambda event: self.calls.append(event['id']) if event is self.ev else None

    def configure(self, w=1, h=1, trigger='touch', solid=False):
        if w > 1 or h > 1:
            self.ev['w'], self.ev['h'] = (w, h)
        for pg in self.ev['pages']:
            pg['trigger'] = trigger
            pg['solid'] = solid
            pg['movement'] = dict(mode='fixed')
        self.world.npcs.invalidate()

    def at(self, cx, cy):
        self.world.player.x = (cx + 0.5) * self.t
        self.world.player.y = (cy + 0.5) * self.t

    def tick(self):
        self.world.update(set(), 0.016, (100000, 100000), False)

    def test_touch_fires_once_per_entry(self):
        self.configure(3, 2)
        ox, oy = (self.ox, self.oy)
        steps = [((ox + 6, oy + 6), 0), ((ox, oy), 1), ((ox + 2, oy + 1), 1), ((ox + 6, oy + 6), 1), ((ox + 1, oy), 2)]
        for cell, expected in steps:
            self.at(*cell)
            self.tick()
            self.assertEqual(len(self.calls), expected)

    def test_single_cell_touch_unchanged(self):
        self.configure()
        self.at(self.ox, self.oy)
        self.tick()
        self.assertEqual(len(self.calls), 1)
        self.at(self.ox + 1, self.oy)
        self.tick()
        self.assertEqual(len(self.calls), 1)
        self.at(self.ox, self.oy)
        self.tick()
        self.assertEqual(len(self.calls), 2)

    def test_interact_reaches_from_the_edge(self):
        self.configure(3, 1, trigger='action')
        t = self.t
        self.world.player.direction = 1
        self.world.player.x = (self.ox + 3) * t + t
        self.world.player.y = (self.oy + 0.5) * t
        self.world.interact()
        self.assertEqual(self.calls, [self.ev['id']])
        self.world.player.x = (self.ox + 3) * t + 2.5 * t
        self.world.interact()
        self.assertEqual(len(self.calls), 1)

    def test_solid_area_blocks_whole_rectangle(self):
        self.configure(2, 2, trigger='action', solid=True)
        t = self.t
        ox, oy = (self.ox, self.oy)
        mm = self.world.collision_map()
        self.assertIn((ox * t, oy * t, (ox + 2) * t, (oy + 2) * t), list(mm['_zones']))
        y = (oy + 1.5) * t
        self.assertFalse(allowed(mm, ox * t - 5, y, ox * t + 5, y))
        self.assertTrue(allowed(mm, ox * t - 50, y, ox * t - 40, y))
        self.assertEqual(self.world.npcs.bodies(), [])

    def test_single_cell_solid_still_uses_body(self):
        self.configure(1, 1, trigger='action', solid=True)
        self.assertEqual(len(self.world.npcs.bodies()), 1)
        self.assertEqual(list(self.world.collision_map()['_zones']), list(object_zones(self.p, self.m)))

    def test_size_survives_save_and_load(self):
        p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        m = p['maps'][p['start_map']]
        ev = m['events'][0]
        ev['w'] = min(3, m['width'] - ev['x'])
        ev['h'] = min(2, m['height'] - ev['y'])
        self.assertTrue(ev['w'] > 1 or ev['h'] > 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'project.json'
            storage.save(path, p)
            again = storage.load(path, self.root)
        copy = next((e for e in again['maps'][again['start_map']]['events'] if e['id'] == ev['id']))
        self.assertEqual((copy['w'], copy['h']), (ev['w'], ev['h']))

    def test_invalid_sizes_are_rejected(self):
        for dims in [(0, 1), (1, 0), (-1, 1), (True, 1), (1.5, 1), (10 ** 6, 1)]:
            p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
            ev = p['maps'][p['start_map']]['events'][0]
            ev['w'], ev['h'] = dims
            with self.assertRaises(ValueError):
                validate(p)
