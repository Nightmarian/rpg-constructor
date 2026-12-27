import tempfile
import types
import unittest
from pathlib import Path
from PIL import Image
from project import storage
from project.schema import page, validate
from engine.scene import Scene
from engine import portraits as P


class DimScale(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = str((Path(self.tmp.name) / 'a.png').resolve())
        Image.new('RGBA', (100, 200), (200, 100, 50, 255)).save(self.file)
        self.pose = dict(id='s1', name='A', file=self.file, x=0.5, y=1.0, scale=0.8, flip=False, crop=[0.0, 0.0, 1.0, 1.0], filters=dict(P.SPRITE_FILTERS))
        self.src = P.source(self.pose)
        self.size = (960, 540)

    def test_quiet_character_shrinks_by_default_and_keeps_feet_and_centre(self):
        full, left, top = P.render(self.src, self.size)
        quiet, qleft, qtop = P.render(self.src, self.size, dict(brightness=0.5))
        self.assertLess(quiet.height, full.height)
        self.assertEqual(qtop + quiet.height, top + full.height)
        self.assertLessEqual(abs((qleft + quiet.width / 2) - (left + full.width / 2)), 1)
        self.assertAlmostEqual(quiet.height / full.height, P.DIM_DEFAULT['scale'], places=1)

    def test_explicit_scale(self):
        full = P.render(self.src, self.size)[0]
        small = P.render(self.src, self.size, dict(scale=0.7))[0]
        self.assertAlmostEqual(small.height / full.height, 0.7, places=1)
        same = P.render(self.src, self.size, dict(scale=1.0))[0]
        self.assertEqual(same.height, full.height)

    def test_check_of_the_dim_settings(self):
        chars = {'c1': dict(name='A', poses=[self.pose])}
        P.check(chars, dict(brightness=0.5, saturation=0.8, scale=0.8))
        P.check(chars, dict(brightness=0.5))
        for bad in (dict(scale=0.3), dict(scale=1.2), dict(scale=True), dict(unknown=1)):
            with self.assertRaises(ValueError):
                P.check(chars, bad)

    def test_project_validation_accepts_the_scale(self):
        p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        p['portraits'] = {'c1': dict(name='A', poses=[self.pose])}
        p['portrait_dim'] = dict(brightness=0.4, saturation=0.7, scale=0.85)
        validate(p)
        p['portrait_dim'] = dict(scale=0.2)
        with self.assertRaises(ValueError):
            validate(p)

    def test_scene_makes_the_listener_smaller_than_the_speaker(self):
        scene = types.SimpleNamespace()
        items = [dict(char='c1', src=self.src), dict(char='c2', src=P.source(dict(self.pose, x=0.2)))]
        ops = Scene.portrait_ops(scene, items, 'c1', self.size, P.DIM_DEFAULT)
        self.assertGreater(ops[0][4], ops[1][4])


if __name__ == '__main__':
    unittest.main()
