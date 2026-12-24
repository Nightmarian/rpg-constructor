import unittest
from pathlib import Path
from project import storage
from project.schema import validate


class VideoSizeTests(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)

    def check(self, size):
        self.p['output_size'] = list(size)
        return validate(self.p)

    def test_allowed(self):
        for size in ((1920, 1080), (1080, 1920), (1080, 1080), (1080, 1350), (1440, 1080), (2560, 1080), (720, 1280), (2160, 3840)):
            with self.subTest(size=size):
                self.check(size)

    def test_rejected(self):
        for size in ((1081, 1920), (100, 100), (3840, 3840), (4000, 1080), (600, 3840), (1920, 500)):
            with self.subTest(size=size):
                with self.assertRaises(ValueError):
                    self.check(size)


if __name__ == '__main__':
    unittest.main()
