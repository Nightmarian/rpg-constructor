import json
import tempfile
import unittest
from pathlib import Path

from engine import game_export as ge
from engine.player_app import resolve_assets, Flag


class ExportTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src = self.root / 'src'
        self.src.mkdir()
        for name in ('bg.png', 'music.m4a', 'клип.mp4', 'font.ttf'):
            (self.src / name).write_bytes(b'x' * 10)
        self.project = {
            'maps': {'room': {'image': str(self.src / 'bg.png'), 'music': str(self.src / 'music.m4a'), 'layers': [{'file': str(self.src / 'bg.png')}]}},
            'font': str(self.src / 'font.ttf'),
            'menu': {'background': {'file': str(self.src / 'bg.png')}, 'sounds': {'click': ''}},
            'commands': [{'type': 'show_video', 'file': str(self.src / 'клип.mp4')}, {'type': 'sound', 'file': str(self.src / 'нет.wav')}],
            'text': 'обычный текст bg.png без пути',
        }

    def tearDown(self):
        self.tmp.cleanup()

    def test_plan_rewrites_and_dedupes(self):
        result = ge.plan(self.project, [self.src])
        self.assertEqual(len(result['files']), 4)
        data = result['data']
        self.assertTrue(data['maps']['room']['image'].startswith('assets/'))
        self.assertEqual(data['maps']['room']['image'], data['menu']['background']['file'])
        self.assertEqual(data['text'], self.project['text'])
        self.assertEqual(len(result['missing']), 1)
        self.assertTrue(result['videos'])
        self.assertTrue(self.project['maps']['room']['image'].startswith(str(self.src)))

    def test_export_and_reexport_keep_id(self):
        out = self.root / 'out'
        first = ge.export_game(self.project, out, 'Моя: игра?', project_dir=self.src)
        folder = Path(first['folder'])
        self.assertEqual(folder.name, 'Моя_ игра_')
        meta = json.loads((folder / 'game' / 'game.json').read_text(encoding='utf-8'))
        self.assertEqual(meta['game_id'], first['game_id'])
        project = json.loads((folder / 'game' / 'project.json').read_text(encoding='utf-8'))
        for relative in (project['maps']['room']['image'], project['font']):
            self.assertTrue((folder / 'game' / relative).is_file())
        self.project['game_id'] = first['game_id']
        (folder / 'saves').mkdir()
        (folder / 'saves' / 'slot_1.json').write_text('{}', encoding='utf-8')
        second = ge.export_game(self.project, out, 'Моя: игра?', project_dir=self.src)
        self.assertEqual(second['game_id'], first['game_id'])
        self.assertTrue((folder / 'saves' / 'slot_1.json').is_file())

    def test_resolve_assets_for_player(self):
        out = self.root / 'out'
        report = ge.export_game(self.project, out, 'G', project_dir=self.src)
        game = Path(report['folder']) / 'game'
        project = json.loads((game / 'project.json').read_text(encoding='utf-8'))
        resolve_assets(project, game)
        self.assertTrue(Path(project['menu']['background']['file']).is_absolute())
        self.assertTrue(Path(project['menu']['background']['file']).is_file())
        self.assertTrue(Flag(True).get())

    def test_loader_error_stops_export(self):
        def bad(path):
            raise ValueError('bad project')
        with self.assertRaises(ValueError):
            ge.export_game(self.project, self.root / 'out', 'G', project_dir=self.src, loader=bad)

    def test_light_player_is_used(self):
        fake = self.root / 'RPG-Player.exe'
        fake.write_bytes(b'MZ player')
        report = ge.export_game(self.project, self.root / 'out', 'Игра', project_dir=self.src, player=fake)
        self.assertTrue(report['light'])
        self.assertEqual((Path(report['folder']) / 'Игра.exe').read_bytes(), b'MZ player')

    def test_icon_png_written(self):
        from PIL import Image
        icon = self.root / 'icon.png'
        Image.new('RGBA', (64, 64), (0, 255, 0, 255)).save(icon)
        report = ge.export_game(self.project, self.root / 'out', 'Игра', project_dir=self.src, icon=icon)
        self.assertTrue(report['icon_window'])
        self.assertTrue((Path(report['folder']) / 'game' / 'icon.png').is_file())

    def test_bad_icon_does_not_break_export(self):
        bad = self.root / 'bad.png'
        bad.write_bytes(b'not an image')
        report = ge.export_game(self.project, self.root / 'out', 'Игра', project_dir=self.src, icon=bad)
        self.assertFalse(report['icon_window'])
        self.assertTrue(report['icon_error'])

    def test_safe_name(self):
        self.assertEqual(ge.safe_name('a/b\\c'), 'a_b_c')
        self.assertEqual(ge.safe_name('  ... '), 'Game')


if __name__ == '__main__':
    unittest.main()
