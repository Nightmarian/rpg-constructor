import unittest

from PIL import Image

from editor.preview_scale import flatten, BACKGROUND


class Flatten(unittest.TestCase):
    def test_transparent_becomes_background(self):
        image = Image.new('RGBA', (2, 1), (255, 0, 0, 0))
        image.putpixel((1, 0), (10, 200, 30, 255))
        flat = flatten(image)
        self.assertEqual(flat.mode, 'RGB')
        self.assertEqual(flat.getpixel((0, 0)), BACKGROUND)
        self.assertEqual(flat.getpixel((1, 0)), (10, 200, 30))

    def test_half_transparent_is_blended(self):
        flat = flatten(Image.new('RGBA', (1, 1), (255, 255, 255, 128)))
        self.assertTrue(all(BACKGROUND[i] < flat.getpixel((0, 0))[i] < 255 for i in range(3)))

    def test_accepts_rgb_input(self):
        self.assertEqual(flatten(Image.new('RGB', (1, 1), (1, 2, 3))).getpixel((0, 0)), (1, 2, 3))


if __name__ == '__main__':
    unittest.main()
