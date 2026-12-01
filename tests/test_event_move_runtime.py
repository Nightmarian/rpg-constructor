import unittest
from pathlib import Path
from project import storage
from engine.world import World
from editor import event_tools as tools

class MovedEventRuntime(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.world = World(self.root, self.p)
        self.npcs = self.world.npcs
        self.m = self.world.map
        self.t = self.m['tile_size']
        active = self.npcs.sync()
        self.assertTrue(active)
        self.ev = next(iter(active.values()))[0]

    def target_cell(self):
        corners = [tools.nearest_free(self.m, 0, 0), tools.nearest_free(self.m, self.m['width'] - 1, self.m['height'] - 1)]
        return next((c for c in corners if c != (self.ev['x'], self.ev['y'])))

    def test_moved_event_changes_runtime_position(self):
        cell = self.target_cell()
        before = self.npcs.position(self.ev)
        tools.move(self.m, self.ev, *cell)
        self.npcs.invalidate()
        expected = ((cell[0] + 0.5) * self.t, (cell[1] + 0.85) * self.t)
        self.assertNotEqual(before, expected)
        self.assertEqual(self.npcs.position(self.ev), expected)
        self.assertEqual(self.npcs.snapshot()[self.world.map_id + ':' + self.ev['id']]['x'], expected[0])

    def test_moving_event_drops_old_target(self):
        state = self.npcs.states[self.world.map_id + ':' + self.ev['id']]
        state['target'] = [0.0, 0.0]
        tools.move(self.m, self.ev, *self.target_cell())
        self.npcs.invalidate()
        self.npcs.sync()
        self.assertIsNone(state['target'])

    def test_unmoved_event_keeps_runtime_position(self):
        key = self.world.map_id + ':' + self.ev['id']
        self.npcs.states[key]['x'] += 10.0
        shifted = self.npcs.states[key]['x']
        self.npcs.invalidate()
        self.npcs.sync()
        self.assertEqual(self.npcs.states[key]['x'], shifted)
