import copy
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from project import storage
from engine.scene import Scene
from engine.world import World

RED = (255, 0, 0, 255)
BLUE = (0, 0, 255, 255)

class Layers(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.count = 0
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.map_id = self.p['start_map']
        self.p['maps'][self.map_id]['events'] = []
        self.p['profiles']['test_hero'] = self.profile('character', BLUE, (40, 40), (20, 40), 4)
        self.p['profiles']['test_red'] = self.profile('object', RED, (40, 40), (20, 40), 1)
        self.p['hero'] = 'test_hero'

    def profile(self, kind, color, size, anchor, rows):
        self.count += 1
        file = Path(self.folder.name) / ('sheet%d.png' % self.count)
        Image.new('RGBA', (size[0], size[1] * rows), color).save(file)
        return dict(kind=kind, file=str(file), frame_size=list(size), counts=[1] * rows, anchor=list(anchor))

    def pixel(self, definition=None, x=100, y=100, at=(100, 80), editor=False):
        p = copy.deepcopy(self.p)
        d = dict(profile='test_red', layer='normal')
        d.update(definition or {})
        p['object_defs'] = {'o': d}
        p['maps'][self.map_id]['objects'] = [{'id': 'a', 'def': 'o', 'x': x, 'y': y}]
        state = World(self.root, p).snapshot(0)
        state['player'].update(x=100, y=100)
        scene = Scene(self.root, p)
        image = scene.draw(p, state, (200, 200), origin=(0, 0), view=(200, 200), editor=editor)
        return image.getpixel(at)

    def test_below_is_behind_hero(self):
        self.assertEqual(self.pixel(dict(layer='below')), BLUE[:3])

    def test_above_is_in_front_of_hero(self):
        self.assertEqual(self.pixel(dict(layer='above')), RED[:3])

    def test_like_hero_sorted_by_y(self):
        self.assertEqual(self.pixel(y=90), BLUE[:3])
        self.assertEqual(self.pixel(y=110), RED[:3])

    def test_sort_offset(self):
        self.assertEqual(self.pixel(dict(sort_offset=20), y=90), RED[:3])
        self.assertEqual(self.pixel(dict(sort_offset=-20), y=110), BLUE[:3])

    def test_opacity(self):
        r, g, b = self.pixel(dict(layer='above', opacity=0.5))
        self.assertAlmostEqual(r, 128, delta=3)
        self.assertAlmostEqual(b, 127, delta=3)
        self.assertEqual(g, 0)

    def test_blend_modes(self):
        self.assertEqual(self.pixel(dict(layer='above', blend='multiply')), (0, 0, 0))
        self.assertEqual(self.pixel(dict(layer='above', blend='add')), (255, 0, 255))
        self.assertEqual(self.pixel(dict(layer='above', blend='screen')), (255, 0, 255))

    def test_objects_visible_in_editor(self):
        self.assertEqual(self.pixel(dict(layer='above'), editor=True), RED[:3])

    def test_partly_or_fully_offscreen_objects(self):
        for x, y in ((-500, -500), (99999, 99999), (100, -30), (-10, 100)):
            with self.subTest(x=x, y=y):
                self.pixel(dict(layer='above'), x=x, y=y)

    def test_large_object_draws_only_visible_part(self):
        self.p['profiles']['test_big'] = self.profile('object', RED, (3000, 3000), (1500, 3000), 1)
        self.assertEqual(self.pixel(dict(profile='test_big', layer='above')), RED[:3])
        self.assertEqual(self.pixel(dict(profile='test_big', layer='above'), at=(5, 5)), RED[:3])
