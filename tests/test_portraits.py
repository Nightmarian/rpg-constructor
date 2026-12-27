import tempfile
import types
import unittest
from pathlib import Path
from PIL import Image
from project import storage
from project.schema import page, validate
from engine.world import World
from engine.scene import Scene
from engine import portraits as P


def pose(pid, name, file, **extra):
    data = dict(id=pid, name=name, file=file, x=0.5, y=1.0, scale=0.8, flip=False, crop=[0.0, 0.0, 1.0, 1.0], filters=dict(P.SPRITE_FILTERS))
    data.update(extra)
    return data


class Portraits(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.first = str((Path(self.tmp.name) / 'first.png').resolve())
        self.second = str((Path(self.tmp.name) / 'second.png').resolve())
        image = Image.new('RGBA', (100, 200), (200, 100, 50, 255))
        image.paste(Image.new('RGBA', (50, 200), (10, 20, 250, 255)), (0, 0))
        image.save(self.first)
        Image.new('RGBA', (120, 200), (20, 200, 20, 255)).save(self.second)
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.p['portraits'] = {'c1': dict(name='Аня', poses=[pose('s1', 'Улыбка', self.first), pose('s2', 'Злость', self.second)]), 'c2': dict(name='Борис', poses=[])}
        self.world = World(self.root, self.p)
        self.ev = self.world.map['events'][0]
        self.world.map['events'][:] = [self.ev]

    def run_commands(self, commands):
        self.ev['pages'] = [page('Т', 'none', 0, commands)]
        self.world.npcs.invalidate()
        self.world.start(self.ev)
        self.world.advance()

    def show(self, char='c1', sprite=None, **extra):
        ref = dict(id=char)
        if sprite:
            ref['pose'] = sprite
        return dict(type='show_portrait', portrait=ref, **extra)

    def check_page(self, commands):
        self.ev['pages'] = [page('Т', 'none', 0, commands)]
        validate(self.p)

    def test_good_commands_pass_validation(self):
        self.check_page([self.show('c1', 's1'), self.show('c1'), self.show('c1', 'deleted'), self.show('c1', 's2', preset='gray'), dict(type='hide_portrait', char='c1'), dict(type='hide_portrait', char='all'), dict(type='text', name='', text='x', speaker='c1')])

    def test_bad_commands_fail_validation(self):
        for bad in (self.show('zz'), self.show('c1', 's1', preset='zzz'), dict(type='hide_portrait', char='zz'), dict(type='text', name='', text='x', speaker='zz')):
            with self.assertRaises(ValueError):
                self.check_page([bad])

    def test_bad_library_fails_validation(self):
        for change in (dict(crop=[0.5, 0.0, 0.5, 1.0]), dict(scale=5), dict(filters=dict(mode='zzz')), dict(filters=dict(tint='red')), dict(x=True)):
            self.p['portraits']['c1']['poses'][0].update(change)
            with self.assertRaises(ValueError):
                validate(self.p)
            self.p['portraits']['c1']['poses'][0] = pose('s1', 'Улыбка', self.first)
        self.p['portrait_dim'] = dict(brightness=9)
        with self.assertRaises(ValueError):
            validate(self.p)

    def test_same_character_is_replaced_in_place(self):
        self.run_commands([self.show('c1', 's1'), dict(self.show('c1', 's2'))])
        self.assertEqual([i['char'] for i in self.world.portraits], ['c1'])
        self.assertEqual(self.world.portraits[0]['src']['file'], self.second)

    def test_hide_one_and_all(self):
        self.run_commands([self.show('c1', 's1'), dict(type='hide_portrait', char='c1')])
        self.assertEqual(self.world.portraits, [])
        self.run_commands([self.show('c1', 's1'), dict(type='hide_portrait', char='all')])
        self.assertEqual(self.world.portraits, [])

    def test_missing_sprite_falls_back_to_the_main_one(self):
        self.run_commands([self.show('c1', 'deleted')])
        self.assertEqual(self.world.portraits[0]['src']['file'], self.first)

    def test_character_without_sprites_shows_nothing(self):
        self.run_commands([self.show('c2')])
        self.assertEqual(self.world.portraits, [])

    def test_preset_changes_the_filters_for_this_show_only(self):
        self.run_commands([self.show('c1', 's1', preset='gray')])
        self.assertEqual(self.world.portraits[0]['src']['filters']['mode'], 'gray')
        self.assertEqual(self.p['portraits']['c1']['poses'][0]['filters']['mode'], 'none')

    def test_state_for_the_screen_has_portraits_and_speaker(self):
        self.run_commands([self.show('c1', 's1'), dict(type='text', name='Аня', text='Привет', speaker='c1')])
        state = self.world.view_state()
        self.assertEqual(state['portraits']['items'][0]['char'], 'c1')
        self.assertEqual(state['portraits']['speaker'], 'c1')
        self.assertEqual(self.world.snapshot(0.0)['portraits']['speaker'], 'c1')

    def test_render_crop_flip_position_and_filters(self):
        size = (960, 540)
        whole, left, top = P.render(P.source(self.p['portraits']['c1']['poses'][0]), size)
        self.assertEqual(top + whole.height, 540)
        self.assertEqual(left + whole.width // 2, 480)
        half = P.render(P.source(pose('x', 'x', self.first, crop=[0.5, 0.0, 1.0, 1.0])), size)[0]
        self.assertLess(half.width, whole.width)
        self.assertEqual(half.getpixel((3, 3))[:3], (200, 100, 50))
        flipped = P.render(P.source(pose('x', 'x', self.first, flip=True)), size)[0]
        self.assertEqual(flipped.getpixel((3, 3))[:3], (200, 100, 50))
        self.assertEqual(whole.getpixel((3, 3))[:3], (10, 20, 250))
        gray = P.render(P.source(self.p['portraits']['c1']['poses'][0], 'gray'), size)[0].getpixel((3, 3))
        self.assertEqual(gray[0], gray[1])
        self.assertEqual(gray[1], gray[2])
        ghost = P.render(P.source(self.p['portraits']['c1']['poses'][0], 'ghost'), size)[0].getpixel((3, 3))
        self.assertLess(ghost[3], 200)

    def test_missing_file_does_not_crash_drawing(self):
        self.assertIsNone(P.render(P.source(pose('x', 'x', self.first + '.gone')), (960, 540)))

    def test_speaker_highlight_dims_the_others(self):
        scene = types.SimpleNamespace()
        items = [dict(char='c1', src=P.source(pose('x', 'x', self.first))), dict(char='c2', src=P.source(pose('y', 'y', self.first, x=0.2)))]
        lit = Scene.portrait_ops(scene, items, None, (960, 540), P.DIM_DEFAULT)
        dim = Scene.portrait_ops(scene, items, 'c1', (960, 540), P.DIM_DEFAULT)
        self.assertEqual(dim[0][0].getpixel((3, 3)), lit[0][0].getpixel((3, 3)))
        self.assertLess(dim[1][0].getpixel((3, 3))[2], lit[1][0].getpixel((3, 3))[2])

    def test_usage_counts_for_deleting(self):
        self.ev['pages'] = [page('Т', 'none', 0, [self.show('c1', 's1'), self.show('c1', 's2'), dict(type='text', name='', text='x', speaker='c1'), dict(type='hide_portrait', char='c1')])]
        self.assertEqual(P.count_uses(self.p, 'c1'), 4)
        self.assertEqual(P.count_uses(self.p, 'c1', 's1'), 1)
        self.assertEqual(P.count_uses(self.p, 'c2'), 0)

    def test_editor_window_opens(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception:
            self.skipTest('нет графического окружения')
        self.addCleanup(root.destroy)
        root.withdraw()
        from editor.portraits_ui import show
        a = types.SimpleNamespace(project=self.p, window=root, dirty=False, invalidate=lambda: None)
        show(a)
        root.update()


if __name__ == '__main__':
    unittest.main()
