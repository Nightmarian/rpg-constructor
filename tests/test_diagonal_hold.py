import unittest
from engine.player import Player, DIAGONAL_HOLD

MAP = dict(tile_size=48, blocked=[])
HERO = dict(profiles=dict(h=dict(kind='character', counts=[8] * 6)), hero='h', speed=100, animation_fps=8)
PLAIN = dict(profiles=dict(h=dict(kind='character', counts=[8] * 4)), hero='h', speed=100, animation_fps=8)


class DiagonalHold(unittest.TestCase):
    def walk(self, settings, *frames):
        p = Player((200, 200))
        for keys, dt in frames:
            p.step(keys, dt, (800, 600), MAP, settings, False)
        return p

    def test_diagonal_stop_keeps_pose(self):
        p = self.walk(HERO, ({'d', 's'}, 0.05), (set(), 0.05))
        self.assertEqual(p.state()['direction'], 4)

    def test_late_release_keeps_pose(self):
        p = self.walk(HERO, ({'d', 's'}, 0.05), ({'d'}, 0.03), (set(), 0.05))
        self.assertEqual(p.state()['direction'], 4)

    def test_long_single_key_turns_axis(self):
        p = self.walk(HERO, ({'d', 's'}, 0.05), ({'d'}, 0.1), ({'d'}, 0.1), (set(), 0.05))
        self.assertEqual(p.state()['direction'], 2)

    def test_other_axis_resets_pose(self):
        p = self.walk(HERO, ({'d', 's'}, 0.05), ({'a'}, 0.03), (set(), 0.05))
        self.assertEqual(p.state()['direction'], 1)

    def test_four_row_hero_has_no_pose(self):
        p = self.walk(PLAIN, ({'d', 's'}, 0.05), (set(), 0.05))
        self.assertIn(p.state()['direction'], (0, 1, 2, 3))

    def test_hold_is_short(self):
        self.assertLessEqual(DIAGONAL_HOLD, 0.2)


if __name__ == '__main__':
    unittest.main()
