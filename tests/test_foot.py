import unittest
from engine.player import Player, foot_width

class Foot(unittest.TestCase):

    def settings(self, width=124, scale=1.0):
        return dict(animation_fps=10, speed=300, hero='h', profiles=dict(h=dict(frame_size=[width, 295], scale=scale)))

    def cells(self, blocked):
        return dict(tile_size=128, blocked=blocked, edges=[])

    def walk(self, key, start, m, settings, collisions=True, frames=200):
        p = Player(start)
        for _ in range(frames):
            p.step({key}, 0.05, (2000, 2000), m, settings, collisions)
        return p

    def test_foot_width(self):
        self.assertAlmostEqual(foot_width(self.settings(), 128), 37.2)
        self.assertAlmostEqual(foot_width(self.settings(32), 128), 9.6)
        self.assertAlmostEqual(foot_width(self.settings(124, 2.0), 128), 57.6)
        self.assertAlmostEqual(foot_width(self.settings(1000), 128), 57.6)
        self.assertEqual(foot_width(dict(hero='x', profiles={}), 128), 0.0)

    def test_side_edge_stops_before_center_reaches_wall(self):
        p = self.walk('d', (100, 64), self.cells([[3, 0]]), self.settings())
        self.assertLessEqual(p.x, 384 - 37.2 + 1e-6)
        self.assertGreater(p.x, 300)

    def test_without_profile_point_goes_up_to_wall(self):
        p = self.walk('d', (100, 64), self.cells([[3, 0]]), dict(animation_fps=10, speed=300))
        self.assertGreater(p.x, 360)
        self.assertLess(p.x, 384)

    def test_left_side_stops_too(self):
        p = self.walk('a', (700, 64), self.cells([[3, 0]]), self.settings())
        self.assertGreaterEqual(p.x, 512 + 37.2 - 1e-6)
        self.assertLess(p.x, 560)

    def test_vertical_wall_unchanged(self):
        p = self.walk('s', (64, 100), self.cells([[0, 2]]), self.settings())
        self.assertLess(p.y, 256)
        self.assertGreater(p.y, 240)

    def test_can_walk_away_when_overlapping(self):
        p = self.walk('a', (100, 64), self.cells([[1, 0]]), self.settings(), frames=20)
        self.assertLess(p.x, 50)

    def test_one_cell_corridor_is_passable(self):
        p = self.walk('d', (64, 192), self.cells([[0, 0], [1, 0], [2, 0], [0, 2], [1, 2], [2, 2]]), self.settings())
        self.assertGreater(p.x, 500)

    def test_collisions_off_ignores_walls(self):
        p = self.walk('d', (100, 64), self.cells([[3, 0]]), self.settings(), collisions=False)
        self.assertGreater(p.x, 400)
