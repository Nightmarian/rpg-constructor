import tempfile
import types
import unittest
from pathlib import Path
from PIL import Image
from project import storage
from project.schema import page, validate
from engine.world import World
from engine import portraits as P


def pose(pid, name, file):
    return dict(id=pid, name=name, file=file, x=0.5, y=1.0, scale=0.8, flip=False, crop=[0.0, 0.0, 1.0, 1.0], filters=dict(P.SPRITE_FILTERS))


class Cast(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.first = str((Path(self.tmp.name) / 'first.png').resolve())
        self.second = str((Path(self.tmp.name) / 'second.png').resolve())
        Image.new('RGBA', (100, 200), (200, 100, 50, 255)).save(self.first)
        Image.new('RGBA', (120, 200), (20, 200, 20, 255)).save(self.second)
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.p['portraits'] = {'c1': dict(name='Аня', poses=[pose('s1', 'Улыбка', self.first), pose('s2', 'Злость', self.second)]), 'c2': dict(name='Борис', poses=[pose('b1', 'Обычный', self.second)]), 'c3': dict(name='Пустой', poses=[])}
        self.world = World(self.root, self.p)
        self.ev = self.world.map['events'][0]
        self.world.map['events'][:] = [self.ev]

    def say(self, **extra):
        cmd = dict(type='text', name='Аня', text='Привет')
        cmd.update(extra)
        self.ev['pages'] = [page('Т', 'none', 0, [cmd])]
        self.world.npcs.invalidate()
        self.world.start(self.ev)
        self.world.advance()

    def check_text(self, **extra):
        self.ev['pages'] = [page('Т', 'none', 0, [dict(type='text', name='', text='x', **extra)])]
        validate(self.p)

    def test_cast_sets_the_scene_in_order(self):
        self.say(cast=[dict(char='c2'), dict(char='c1', pose='s2', preset='gray')], speaker='c1')
        self.assertEqual([i['char'] for i in self.world.portraits], ['c2', 'c1'])
        self.assertEqual(self.world.portraits[1]['src']['file'], self.second)
        self.assertEqual(self.world.portraits[1]['src']['filters']['mode'], 'gray')
        self.assertEqual(self.world.view_state()['portraits']['speaker'], 'c1')

    def test_empty_cast_clears_the_scene(self):
        self.world.portraits = [dict(char='c1', src=P.resolve(self.p, dict(id='c1')))]
        self.say(cast=[])
        self.assertEqual(self.world.portraits, [])

    def test_text_without_cast_keeps_the_scene(self):
        self.world.portraits = [dict(char='c1', src=P.resolve(self.p, dict(id='c1')))]
        self.say()
        self.assertEqual([i['char'] for i in self.world.portraits], ['c1'])

    def test_missing_sprite_falls_back_and_empty_character_is_skipped(self):
        self.say(cast=[dict(char='c1', pose='deleted'), dict(char='c3')])
        self.assertEqual([i['char'] for i in self.world.portraits], ['c1'])
        self.assertEqual(self.world.portraits[0]['src']['file'], self.first)

    def test_validation(self):
        self.check_text(cast=[dict(char='c1'), dict(char='c2', pose='anything', preset='ghost')])
        self.check_text(cast=[])
        for bad in ([dict(char='zz')], [dict(char='c1'), dict(char='c1')], [dict(char='c1', preset='zzz')], 'c1', [dict(char='c1')] * 9):
            with self.assertRaises(ValueError):
                self.check_text(cast=bad)

    def test_usage_counts_include_the_cast(self):
        self.ev['pages'] = [page('Т', 'none', 0, [dict(type='text', name='', text='x', cast=[dict(char='c1', pose='s1'), dict(char='c2')]), dict(type='text', name='', text='y', cast=[dict(char='c1', pose='s2')])])]
        self.assertEqual(P.count_uses(self.p, 'c1'), 2)
        self.assertEqual(P.count_uses(self.p, 'c1', 's1'), 1)
        self.assertEqual(P.count_uses(self.p, 'c2'), 1)

    def test_editor_helpers_round_trip(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception:
            self.skipTest('нет графического окружения')
        self.addCleanup(root.destroy)
        root.withdraw()
        from editor.command_ui import cast_members, cast_var_rows
        members = [dict(char='c1', pose='s2', preset='gray'), dict(char='c2')]
        self.assertEqual(cast_members(self.p, cast_var_rows(self.p, members)), members)
        rows = cast_var_rows(self.p, [dict(char='c1'), dict(char='c1', pose='s2')])
        with self.assertRaises(ValueError):
            cast_members(self.p, rows)


if __name__ == '__main__':
    unittest.main()
