import unittest
from pathlib import Path
from project import storage
from project.schema import page, validate
from engine.dialogue_style import check
from engine.text import pages
from engine.world import World


class TextWindow(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.world = World(self.root, self.p)
        self.ev = self.world.map['events'][0]
        self.world.map['events'][:] = [self.ev]

    def test_window_overrides_are_accepted(self):
        check(dict(opacity=40, height=220, margin=10), True)
        check(dict(opacity=0, height=60, margin=0), True)
        check(dict(opacity=100, height=400, margin=120), True)

    def test_bad_window_overrides_are_rejected(self):
        for bad in (dict(opacity=101), dict(opacity=-1), dict(height=59), dict(height=401), dict(margin=-1), dict(margin=121), dict(height=100.5), dict(opacity='50')):
            with self.assertRaises(ValueError):
                check(bad, True)

    def test_validation_of_a_text_command_with_window_overrides(self):
        self.ev['pages'] = [page('Т', 'none', 0, [dict(type='text', name='', text='x', style=dict(opacity=30, height=200, margin=40))])]
        validate(self.p)
        self.ev['pages'] = [page('Т', 'none', 0, [dict(type='text', name='', text='x', style=dict(height=5))])]
        with self.assertRaises(ValueError):
            validate(self.p)

    def test_world_passes_the_overrides_to_the_dialogue(self):
        self.ev['pages'] = [page('Т', 'none', 0, [dict(type='text', name='', text='Привет', style=dict(opacity=35, height=220, margin=50))])]
        self.world.npcs.invalidate()
        self.world.start(self.ev)
        self.world.advance()
        style = self.world.dialogue[0]['style']
        self.assertEqual((style['opacity'], style['height'], style['margin']), (35, 220, 50))

    def test_narrower_window_wraps_the_text_into_more_lines(self):
        text = ' '.join(['слово'] * 120)

        def count(margin):
            return sum(len(pg['lines']) for pg in pages(self.root, self.p, '', text, dict(margin=margin, height=400)))
        self.assertGreater(count(120), count(0))


if __name__ == '__main__':
    unittest.main()
