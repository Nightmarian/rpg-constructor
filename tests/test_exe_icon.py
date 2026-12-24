import io
import os
import struct
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine import exe_icon as ei


def fake_exe(section=b'A' * 600, overlay=b'PYZ-ARCHIVE' * 50):
    head = bytearray(0x40) + b'PE\0\0' + bytearray(20)
    struct.pack_into('<H', head, 0x40 + 4 + 2, 1)
    struct.pack_into('<H', head, 0x40 + 4 + 16, 0)
    struct.pack_into('<I', head, 0x3c, 0x40)
    table = bytearray(40)
    pointer = 0x200
    struct.pack_into('<II', table, 16, len(section), pointer)
    data = bytes(head) + bytes(table)
    data += bytes(pointer - len(data)) + section + overlay
    return data


class IconTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.png = self.dir / 'i.png'
        Image.new('RGBA', (100, 60), (255, 0, 0, 255)).save(self.png)

    def test_ico_and_group(self):
        ico = ei.make_ico(self.png)
        entries = ei.split_ico(ico)
        self.assertGreaterEqual(len(entries), 5)
        raw = ei.group_data(entries, 200)
        self.assertEqual(struct.unpack_from('<HHH', raw)[2], len(entries))
        self.assertEqual(len(raw), 6 + 14 * len(entries))

    def test_png_is_square(self):
        out = self.dir / 'o.png'
        ei.make_png(self.png, out)
        self.assertEqual(Image.open(out).size, (256, 256))

    def test_overlay_kept_when_update_drops_it(self):
        path = self.dir / 'a.exe'
        overlay = b'PYZ-ARCHIVE' * 50
        path.write_bytes(fake_exe(overlay=overlay))

        def update(work, ico):
            Path(work).write_bytes(fake_exe(section=b'B' * 1200, overlay=b''))
            return True
        self.assertTrue(ei.set_exe_icon(path, b'ico', update=update))
        data = path.read_bytes()
        self.assertTrue(data.endswith(overlay))
        self.assertEqual(data[ei.pe_end(data):], overlay)

    def test_failure_keeps_original(self):
        path = self.dir / 'a.exe'
        original = fake_exe()
        path.write_bytes(original)
        self.assertFalse(ei.set_exe_icon(path, b'ico', update=lambda w, i: False))
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse((self.dir / 'a.exe.icon_tmp').exists())


if __name__ == '__main__':
    unittest.main()
