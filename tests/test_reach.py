import copy
import tempfile
import unittest
from pathlib import Path
from project import storage
from project.schema import validate
from engine import passage
from engine.world import World


class Reach(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.world = World(self.root, self.p)
        self.m = self.world.map
        self.t = self.m['tile_size']
        self.ev = next(iter(self.world.npcs.sync().values()))[0]
        self.m['events'][:] = [self.ev]
        for key in ('w', 'h', 'ox', 'oy', 'grow', 'reach'):
            self.ev.pop(key, None)
        for pg in self.ev['pages']:
            pg['trigger'] = 'action'
            pg['solid'] = False
            pg['movement'] = dict(mode='fixed')
        self.world.npcs.invalidate()
        self.started = []
        self.world.start = lambda e: self.started.append(e['id'])
        self.ox, self.oy = self.world.origin(self.ev)
        self.world.player.direction = 2

    def stand(self, cells_left, shift=0.0):
        self.world.player.x = (self.ox - cells_left + 0.5 + shift) * self.t
        self.world.player.y = (self.oy + 0.5) * self.t
        self.world.interact_cooldown = 0.0
        self.started.clear()
        self.world.interact()
        return bool(self.started)

    def strip(self, cell_x):
        x = cell_x * self.t
        top = (self.oy - 3) * self.t
        bottom = (self.oy + 4) * self.t
        self.m['reach_frames'] = [dict(points=[[x - 2, top], [x + 2, top], [x + 2, bottom], [x - 2, bottom]])]

    def test_default_reach_is_one_cell(self):
        self.assertTrue(self.stand(1))
        self.assertFalse(self.stand(2))

    def test_project_reach_extends_the_distance(self):
        self.world.project['reach'] = 2
        self.assertTrue(self.stand(2))
        self.assertFalse(self.stand(3))

    def test_event_reach_overrides_the_project(self):
        self.world.project['reach'] = 3
        self.ev['reach'] = 1
        self.assertFalse(self.stand(2))
        self.ev['reach'] = 3
        self.assertTrue(self.stand(3))

    def test_fraction_below_one_needs_a_close_hero(self):
        self.world.project['reach'] = 0.3
        self.assertFalse(self.stand(1))
        self.assertTrue(self.stand(1, 0.4))
        self.assertFalse(self.stand(2, 0.4))

    def test_fraction_above_one_reaches_part_of_the_next_cell(self):
        self.world.project['reach'] = 1.5
        self.assertTrue(self.stand(1))
        self.assertTrue(self.stand(2))
        self.assertFalse(self.stand(2, -0.3))
        self.assertFalse(self.stand(3, 0.4))

    def test_event_fraction_overrides_the_project(self):
        self.world.project['reach'] = 3
        self.ev['reach'] = 0.3
        self.assertFalse(self.stand(1))
        self.assertTrue(self.stand(1, 0.4))

    def test_frame_blocks_the_reach(self):
        self.world.project['reach'] = 3
        self.assertTrue(self.stand(2))
        self.strip(self.ox - 1)
        self.assertFalse(self.stand(2))
        self.assertFalse(self.stand(3))

    def test_frame_between_neighbours_blocks_too(self):
        self.assertTrue(self.stand(1))
        self.strip(self.ox)
        self.assertFalse(self.stand(1))

    def test_frame_elsewhere_changes_nothing(self):
        self.world.project['reach'] = 3
        self.strip(self.ox + 5)
        self.assertTrue(self.stand(2))

    def test_frame_geometry(self):
        box = [[0, 0], [10, 0], [10, 10], [0, 10]]
        self.assertTrue(passage.frame_blocks(box, 5, 5, 20, 5))
        self.assertTrue(passage.frame_blocks(box, 20, 5, 5, 5))
        self.assertFalse(passage.frame_blocks(box, 2, 2, 8, 8))
        self.assertFalse(passage.frame_blocks(box, 20, 20, 30, 30))
        self.assertTrue(passage.frame_blocks(box, -5, 5, 15, 5))
        self.assertFalse(passage.frame_blocks([[0, 0], [1, 1]], -5, 5, 15, 5))
        self.assertFalse(passage.reach_blocked({}, 0, 0, 5, 5))

    def test_validation(self):
        def check(project_reach=None, event_reach=None):
            p = copy.deepcopy(self.p)
            if project_reach is not None:
                p['reach'] = project_reach
            e = p['maps'][p['start_map']]['events'][0]
            for key in ('w', 'h', 'ox', 'oy', 'grow'):
                e.pop(key, None)
            if event_reach is not None:
                e['reach'] = event_reach
            validate(p)
        check(1)
        check(10)
        check(None, 4)
        check(0.3)
        check(1.5, 2.5)
        check(0.1)
        for bad in (0, 0.05, 11, True, '2', float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                check(bad)
            with self.assertRaises(ValueError):
                check(None, bad)

    def test_frames_and_reach_survive_save_and_load(self):
        p = copy.deepcopy(self.p)
        p['reach'] = 3
        m = p['maps'][p['start_map']]
        m['reach_frames'] = [dict(points=[[0, 0], [10, 0], [10, 10], [0, 10]])]
        m['events'][0]['reach'] = 2
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'project.json'
            storage.save(path, p)
            again = storage.load(path, self.root)
        m2 = again['maps'][again['start_map']]
        self.assertEqual(again['reach'], 3)
        self.assertEqual(m2['reach_frames'], [dict(points=[[0, 0], [10, 0], [10, 10], [0, 10]])])
        self.assertEqual(m2['events'][0]['reach'], 2)


if __name__ == '__main__':
    unittest.main()
