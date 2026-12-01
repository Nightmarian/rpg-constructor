import copy
import unittest
from pathlib import Path
from project import storage
from project.schema import validate
from engine.passage import allowed
from engine.world import World
from engine.zones import object_zones

SIZE = (1536, 1024)

class Zones(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.profile = next((k for k, s in self.p['profiles'].items() if s['kind'] == 'object'))
        self.mid = self.p['start_map']
        self.map = self.p['maps'][self.mid]
        self.p['object_defs'] = {'wall': dict(name='Wall', profile=self.profile, layer='normal', zones=[[-50, -20, 100, 40]])}
        self.map['events'] = []
        self.map['objects'] = [{'id': 'w', 'def': 'wall', 'x': 700, 'y': 600}]

    def blocked_map(self):
        m = dict(self.map)
        m['_zones'] = object_zones(self.p, self.map)
        return m

    def test_zone_is_relative_to_anchor(self):
        self.assertEqual(object_zones(self.p, self.map), [(650, 580, 750, 620)])
        validate(self.p)

    def test_no_zones_means_passable(self):
        self.p['object_defs']['wall']['zones'] = []
        self.assertEqual(object_zones(self.p, self.map), [])

    def test_cannot_enter(self):
        m = self.blocked_map()
        self.assertFalse(allowed(m, 640, 600, 660, 600))
        self.assertFalse(allowed(m, 760, 600, 740, 600))
        self.assertFalse(allowed(m, 700, 570, 700, 590))
        self.assertTrue(allowed(m, 640, 560, 660, 560))

    def test_can_leave_when_inside(self):
        m = self.blocked_map()
        self.assertTrue(allowed(m, 700, 600, 800, 600))
        self.assertTrue(allowed(m, 700, 600, 710, 600))

    def test_hero_is_stopped(self):
        w = World(self.root, self.p)
        w.player.x = 620
        w.player.y = 600
        w.update({'d'}, 0.25, SIZE, True)
        self.assertLess(w.player.x, 650)

    def test_collisions_off_passes_through(self):
        w = World(self.root, self.p)
        w.player.x = 620
        w.player.y = 600
        w.update({'d'}, 0.25, SIZE, False)
        self.assertGreater(w.player.x, 650)

    def test_npc_is_stopped(self):
        demo = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.map['events'] = demo['maps'][self.mid]['events'][:1]
        self.map['events'][0]['pages'][0]['movement'] = dict(mode='route', speed=128, delay=0, repeat=False, route=[{'op': 'right'}])
        self.map['objects'] = [{'id': 'n', 'def': 'wall', 'x': 720, 'y': 620}]
        w = World(self.root, self.p)
        for _ in range(8):
            w.update(set(), 0.25, SIZE, False)
        x = w.npcs.snapshot()['Сосед']['x']
        self.assertLess(x, 670)
        self.assertGreater(x, 576)
