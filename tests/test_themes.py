import tempfile
import unittest
from pathlib import Path

import numpy as np

from editor import ambient
from editor.theme_colors import PALETTES, THEME_TITLES, contrast
from editor.theme_preferences import load_music, save_music, load_theme, save_theme


class Palettes(unittest.TestCase):

    def test_titles_match_palettes(self):
        self.assertEqual([k for k, _ in THEME_TITLES], list(PALETTES))
        for key in ('hacker', 'lambda', 'after_eight', 'space_night', 'space_nebula'):
            self.assertIn(key, PALETTES)

    def test_every_palette_readable(self):
        for name, p in PALETTES.items():
            for state in ('button', 'hover', 'pressed', 'field', 'bg', 'panel'):
                self.assertGreaterEqual(contrast(p['fg'], p[state]), 4.5, (name, state))
            self.assertGreaterEqual(contrast(p['selected'], p['select']), 4.5, name)

    def test_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            self.assertEqual(load_theme(path), 'light')
            save_theme(path, 'hacker')
            self.assertEqual(load_theme(path), 'hacker')
            with self.assertRaises(ValueError):
                save_theme(path, 'unknown')
            self.assertFalse(load_music(path)['on'])
            save_music(path, volume=55, track='Лунный сад')
            music = load_music(path)
            self.assertEqual((music['on'], music['volume'], music['track']), (False, 55, 'Лунный сад'))
            self.assertEqual(load_theme(path), 'hacker')
            save_music(path, volume=999, on=True)
            self.assertEqual(load_music(path)['volume'], 100)


class Player(unittest.TestCase):

    def make(self):
        engine = ambient.Engine()
        engine.data = (np.arange(1000, dtype=np.int16) % 200 + 1000).astype(np.int16)
        engine.index = 0
        engine.target = 0.5
        return engine

    def test_silent_by_default(self):
        engine = ambient.Engine()
        self.assertEqual(int(np.abs(engine.chunk(512, np)).sum()), 0)

    def test_fade_in_and_loop(self):
        engine = self.make()
        first = engine.chunk(100, np)
        self.assertEqual(len(first), 200)
        self.assertLess(int(np.abs(first[:20]).max()), 200)
        for _ in range(200):
            last = engine.chunk(2048, np)
        self.assertAlmostEqual(engine.gain, 0.5, places=3)
        self.assertTrue(engine.finished)
        self.assertGreater(int(np.abs(last).max()), 0)

    def test_pause_fades_to_silence(self):
        engine = self.make()
        for _ in range(100):
            engine.chunk(2048, np)
        engine.paused = True
        for _ in range(100):
            chunk = engine.chunk(2048, np)
        self.assertEqual(int(np.abs(chunk).sum()), 0)

    def test_next_track_replaces_after_end(self):
        engine = self.make()
        engine.gain = 0.5
        engine.next = (1, np.full(600, 7000, dtype=np.int16))
        for _ in range(3):
            engine.chunk(500, np)
        self.assertEqual(engine.index, 1)
        self.assertIsNone(engine.next)

    def test_repeat_keeps_track(self):
        engine = self.make()
        engine.repeat = True
        engine.gain = 0.5
        engine.next = (1, np.full(600, 7000, dtype=np.int16))
        for _ in range(4):
            engine.chunk(500, np)
        self.assertEqual(engine.index, 0)
        self.assertIsNotNone(engine.next)

    def test_repeat_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            self.assertFalse(load_music(path)['repeat'])
            save_music(path, repeat=True)
            self.assertTrue(load_music(path)['repeat'])

    def test_colorref(self):
        from editor.theme_colors import colorref, is_dark
        self.assertEqual(colorref('#112233'), 0x332211)
        self.assertTrue(is_dark('#050816'))
        self.assertFalse(is_dark('#edf0f4'))

    def test_volume_curve(self):
        self.assertEqual(ambient.gain_for(0), 0.0)
        self.assertLess(ambient.gain_for(30), ambient.gain_for(60))
        self.assertLessEqual(ambient.gain_for(100), ambient.MAX_GAIN)

    def test_find_tracks(self):
        with tempfile.TemporaryDirectory() as folder:
            music = Path(folder) / 'assets' / 'ambient'
            music.mkdir(parents=True)
            (music / 'b_two.wav').write_bytes(b'x')
            (music / 'a_one.mp3').write_bytes(b'x')
            (music / 'note.txt').write_bytes(b'x')
            self.assertEqual([n for n, _ in ambient.find_tracks(folder)], ['a one', 'b two'])


if __name__ == '__main__':
    unittest.main()
