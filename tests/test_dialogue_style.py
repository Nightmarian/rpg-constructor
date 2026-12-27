import unittest
from pathlib import Path
from PIL import ImageChops
from project import storage
from project.schema import page, validate
from engine.world import World
from engine.scene import Scene
from engine.text import pages
from engine.dialogue_style import DEFAULTS, resolve, check


class Style(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.world = World(self.root, self.p)
        self.ev = self.world.map['events'][0]
        self.world.map['events'][:] = [self.ev]

    def run_command(self, cmd):
        self.ev['pages'] = [page('Т', 'none', 0, [cmd])]
        self.world.npcs.invalidate()
        self.world.start(self.ev)

    def run_text(self, text='abc def ghi', style=None):
        cmd = dict(type='text', name='Н', text=text)
        if style:
            cmd['style'] = style
        self.run_command(cmd)

    def test_defaults_keep_the_old_look(self):
        self.assertEqual(resolve(self.p), DEFAULTS)
        self.assertEqual(pages(self.root, self.p, 'Н', 'коротко')[0]['style'], DEFAULTS)

    def test_height_changes_pagination(self):
        text = '\n'.join((str(i) for i in range(60)))
        small = len(pages(self.root, self.p, '', text))
        self.p['dialogue_style'] = {'height': 300}
        big = len(pages(self.root, self.p, '', text))
        self.assertLess(big, small)

    def test_override_wins_over_project_style(self):
        self.p['dialogue_style'] = {'position': 'top', 'speed': 5}
        style = pages(self.root, self.p, '', 'x')[0]['style']
        self.assertEqual((style['position'], style['speed']), ('top', 5))
        style = pages(self.root, self.p, '', 'x', {'position': 'center'})[0]['style']
        self.assertEqual((style['position'], style['speed']), ('center', 5))

    def test_check(self):
        check(dict(position='top', height=100, box_color='#000000'))
        check(dict(speed=3, position='top'), True)
        for bad in [dict(position='left'), dict(height=10), dict(height=100.5), dict(box_color='red'), dict(box_color='#12345'), dict(unknown=1), dict(opacity=101), dict(speed=-1), 'x']:
            with self.assertRaises(ValueError):
                check(bad)
        with self.assertRaises(ValueError):
            check(dict(box_color='#000000'), True)

    def test_project_and_command_validation(self):
        self.p['dialogue_style'] = {'height': 999}
        with self.assertRaises(ValueError):
            validate(self.p)
        self.p['dialogue_style'] = {'height': 200, 'opacity': 80}
        self.ev['pages'] = [page('Т', 'none', 0, [dict(type='text', name='Н', text='x', style={'position': 'top'})])]
        validate(self.p)
        self.ev['pages'][0]['commands'][0]['style'] = {'box_color': '#000000'}
        with self.assertRaises(ValueError):
            validate(self.p)

    def test_typing_needs_two_presses(self):
        w = self.world
        self.run_text('abc def ghi', {'speed': 1})
        self.assertIsNotNone(w.typed_chars())
        w.interact()
        self.assertIsNone(w.typed_chars())
        self.assertEqual(len(w.dialogue), 1)
        w.interact()
        self.assertEqual(w.dialogue, [])

    def test_choice_waits_for_typing(self):
        w = self.world
        options = [dict(label='Да', commands=[]), dict(label='Нет', commands=[])]
        self.run_command(dict(type='choice', name='Н', text='Вопрос', options=options, style={'speed': 1}))
        self.assertIsNone(w.choice_view())
        w.choice_step(1)
        self.assertEqual(w.choice['index'], 0)
        w.interact()
        self.assertIsNotNone(w.choice_view())

    def test_scene_follows_position_typing_and_opacity(self):
        scene = Scene(self.root, self.p)
        self.run_text('Привет')
        state = self.world.view_state()
        bottom = scene.draw(self.p, state, (960, 540))
        plain = scene.draw(self.p, dict(state, dialogue=[]), (960, 540))
        page_style = state['dialogue'][0]['style']
        top_page = dict(state['dialogue'][0], style=dict(page_style, position='top'))
        top = scene.draw(self.p, dict(state, dialogue=[top_page]), (960, 540))
        self.assertIsNotNone(ImageChops.difference(bottom, top).getbbox())
        self.assertIsNone(ImageChops.difference(top.crop((0, 400, 960, 540)), plain.crop((0, 400, 960, 540))).getbbox())
        self.assertIsNone(ImageChops.difference(bottom.crop((0, 0, 960, 170)), plain.crop((0, 0, 960, 170))).getbbox())
        typed = scene.draw(self.p, dict(state, typed=0), (960, 540))
        self.assertIsNotNone(ImageChops.difference(bottom, typed).getbbox())
        faint_page = dict(state['dialogue'][0], style=dict(page_style, opacity=0))
        faint = scene.draw(self.p, dict(state, dialogue=[faint_page]), (960, 540))
        self.assertIsNotNone(ImageChops.difference(bottom, faint).getbbox())
