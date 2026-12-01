import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
from project import storage
from project.schema import validate
from engine.scene import Scene
from engine.world import World
from editor.object_tools import paint, find, draw_order, remove

class ObjectTools(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.p['profiles']['box'] = self.profile('box.png', lambda x, y: (255, 0, 0, 255))
        self.p['profiles']['half'] = self.profile('half.png', lambda x, y: (255, 0, 0, 255) if x >= 20 else (0, 0, 0, 0))
        self.p['object_defs'] = {'low': dict(name='Low', profile='box', layer='below'), 'mid': dict(name='Mid', profile='box', layer='normal'), 'high': dict(name='High', profile='half', layer='above')}
        self.a = SimpleNamespace(project=self.p, world=World(self.root, self.p), scene=Scene(self.root, self.p), object_def='mid', object_snap=SimpleNamespace(get=lambda: False), selected_object=None, drag_object=None, drag_offset=(0, 0), dirty=False, status=SimpleNamespace(set=lambda text: None), invalidate=lambda: None)
        self.objects = self.a.world.map['objects']

    def profile(self, name, color):
        file = Path(self.folder.name) / name
        image = Image.new('RGBA', (40, 40))
        image.putdata([color(i % 40, i // 40) for i in range(1600)])
        image.save(file)
        return dict(name=name, kind='object', file=str(file), frame_size=[40, 40], counts=[1], anchor=[20, 40])

    def test_click_on_empty_places_and_selects(self):
        paint(self.a, 500, 300, False, False)
        self.assertEqual(len(self.objects), 1)
        o = self.objects[0]
        self.assertEqual((o['def'], o['x'], o['y']), ('mid', 500, 300))
        self.assertEqual(self.a.selected_object, o['id'])
        self.assertTrue(self.a.dirty)
        validate(self.p)

    def test_snap_to_cell_bottom_center(self):
        self.a.object_snap = SimpleNamespace(get=lambda: True)
        paint(self.a, 200, 300, False, False)
        o = self.objects[0]
        self.assertEqual((o['x'], o['y']), (192, 384))

    def test_press_on_object_selects_and_drag_keeps_offset(self):
        paint(self.a, 500, 300, False, False)
        paint(self.a, 510, 290, False, False)
        self.assertEqual(len(self.objects), 1)
        paint(self.a, 560, 340, False, True)
        o = self.objects[0]
        self.assertEqual((o['x'], o['y']), (550, 350))

    def test_new_object_can_be_dragged_at_once(self):
        paint(self.a, 500, 300, False, False)
        paint(self.a, 600, 320, False, True)
        o = self.objects[0]
        self.assertEqual((o['x'], o['y']), (600, 320))

    def test_drag_without_press_does_nothing(self):
        self.objects.append({'id': 'x', 'def': 'mid', 'x': 100, 'y': 100})
        self.a.selected_object = 'x'
        paint(self.a, 300, 300, False, True)
        self.assertEqual((self.objects[0]['x'], self.objects[0]['y']), (100, 100))

    def test_object_can_be_dragged_outside_map(self):
        paint(self.a, 500, 300, False, False)
        paint(self.a, -300, -200, False, True)
        validate(self.p)

    def test_right_click_removes_and_clears_selection(self):
        paint(self.a, 500, 300, False, False)
        paint(self.a, 500, 280, True, False)
        self.assertEqual(self.objects, [])
        self.assertIsNone(self.a.selected_object)

    def test_transparent_part_does_not_hide_lower_object(self):
        self.objects.append({'id': 'l', 'def': 'low', 'x': 500, 'y': 500})
        self.objects.append({'id': 'h', 'def': 'high', 'x': 500, 'y': 500})
        self.assertEqual(find(self.a, 490, 480)['id'], 'l')
        self.assertEqual(find(self.a, 510, 480)['id'], 'h')

    def test_nothing_chosen_does_not_place(self):
        self.a.object_def = None
        paint(self.a, 500, 300, False, False)
        self.assertEqual(self.objects, [])

    def test_order_layer_then_y(self):
        self.objects.extend([{'id': '1', 'def': 'high', 'x': 0, 'y': 0}, {'id': '2', 'def': 'low', 'x': 0, 'y': 900}, {'id': '3', 'def': 'mid', 'x': 0, 'y': 10}])
        ids = [o['id'] for _, _, o, _ in draw_order(self.a.world.map, self.p['object_defs'])]
        self.assertEqual(ids, ['2', '3', '1'])

    def test_remove_function(self):
        paint(self.a, 500, 300, False, False)
        remove(self.a, self.objects[0])
        self.assertEqual(self.objects, [])
