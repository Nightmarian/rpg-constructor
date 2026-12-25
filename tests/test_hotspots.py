import os
import tempfile
import unittest
from PIL import Image
from engine import hotspots


class HotspotsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.bg = os.path.join(self.dir, 'bg.png')
        Image.new('RGBA', (400, 200), (30, 30, 30, 255)).save(self.bg)
        self.mug = os.path.join(self.dir, 'mug.png')
        im = Image.new('RGBA', (40, 40), (0, 0, 0, 0))
        for x in range(10, 30):
            for y in range(10, 30):
                im.putpixel((x, y), (200, 50, 50, 255))
        im.save(self.mug)

    def test_geometry_fits_and_centers(self):
        bg = hotspots.load(self.bg)
        f, ox, oy, pw, ph = hotspots.geometry(bg, (800, 800))
        self.assertEqual((f, ox, pw, ph), (2.0, 0, 800, 400))
        self.assertEqual(oy, 200)

    def test_pick_uses_alpha(self):
        layers = [dict(file=self.mug, x=100, y=50, scale=1.0)]
        self.assertEqual(hotspots.pick(layers, [0], (120 + 5, 60 + 5), 1.0, 0, 0), 0)
        self.assertIsNone(hotspots.pick(layers, [0], (101, 51), 1.0, 0, 0))
        self.assertIsNone(hotspots.pick(layers, [0], (5, 5), 1.0, 0, 0))

    def test_top_layer_wins(self):
        layers = [dict(file=self.mug, x=0, y=0), dict(file=self.mug, x=0, y=0)]
        self.assertEqual(hotspots.pick(layers, [0, 1], (20, 20), 1.0, 0, 0), 1)
        self.assertEqual(hotspots.pick(layers, [0], (20, 20), 1.0, 0, 0), 0)

    def test_scale_and_offset(self):
        layers = [dict(file=self.mug, x=0, y=0, scale=2.0)]
        self.assertEqual(hotspots.pick(layers, [0], (50 + 40, 30 + 40), 1.0, 50, 30), 0)

    def test_visible_respects_hidden_flag_and_condition(self):
        cmd = dict(layers=[dict(file='a'), dict(file='b', condition=dict(item='item_001', item_op='==', item_value=0))])
        flags = {'item:item_001': 1}
        self.assertEqual(hotspots.visible(cmd, flags, {}, 'k'), [0])
        flags['item:item_001'] = 0
        self.assertEqual(hotspots.visible(cmd, flags, {}, 'k'), [0, 1])
        flags[hotspots.hidden_key('k', 0)] = True
        self.assertEqual(hotspots.visible(cmd, flags, {}, 'k'), [1])

    def test_highlight_sizes(self):
        img = hotspots.load(self.mug)
        out, pad = hotspots.highlighted(img, 'outline', 3)
        self.assertEqual((pad, out.size), (3, (46, 46)))
        out, pad = hotspots.highlighted(img, 'bright', 3)
        self.assertEqual((pad, out.size), (0, (40, 40)))
        self.assertEqual(out.getpixel((0, 0))[3], 0)

    def test_check(self):
        ok = dict(background='bg.png', layers=[dict(file='m.png', x=1, y=2, scale=1.0, commands=[])])
        seen = []
        hotspots.check(ok, lambda cond: seen.append(cond), lambda items, depth: seen.append(depth), 0)
        self.assertEqual(len(seen), 2)
        for bad in (dict(layers=[]), dict(background='x', layers=[]), dict(background='x', layers=[dict(file='')]),
                    dict(background='x', layers=[dict(file='m', scale=0)])):
            with self.assertRaises(ValueError):
                hotspots.check(bad, lambda c: None, lambda i, d: None, 0)


if __name__ == '__main__':
    unittest.main()
