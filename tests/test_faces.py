import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageChops
from project import storage
from project.schema import page, validate
from engine.world import World
from engine.scene import Scene
from engine.text import pages
from engine.faces import check, cell, uses


class Faces(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sheet = str((Path(self.tmp.name) / 'sheet.png').resolve())
        image = Image.new('RGBA', (160, 80))
        for i in range(8):
            image.paste(Image.new('RGBA', (40, 40), (i * 30, 100, 200 - i * 20, 255)), (i % 4 * 40, i // 4 * 40))
        image.save(self.sheet)
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.p['faces'] = {'f1': dict(name='Аня', emotions=[dict(id='e' + str(i + 1), name='Эмоция ' + str(i + 1), file=self.sheet, cols=4, rows=2, index=i) for i in range(8)])}
        self.world = World(self.root, self.p)
        self.ev = self.world.map['events'][0]
        self.world.map['events'][:] = [self.ev]

    def run_text(self, text='Привет', face=None):
        cmd = dict(type='text', name='Аня', text=text)
        if face:
            cmd['face'] = face
        self.ev['pages'] = [page('Т', 'none', 0, [cmd])]
        self.world.npcs.invalidate()
        self.world.start(self.ev)

    def test_cell_crops_the_right_face(self):
        pixel = cell(self.sheet, 4, 2, 5).getpixel((2, 2))
        self.assertEqual(pixel[:3], (150, 100, 100))
        self.assertEqual(cell(self.sheet, 4, 2, 0).size, (40, 40))

    def test_library_has_no_size_limit(self):
        emotions = [dict(id='e' + str(i), name='Э' + str(i), file=self.sheet, cols=1, rows=1, index=0) for i in range(300)]
        self.p['faces']['f2'] = dict(name='Много', emotions=emotions)
        check(self.p['faces'])
        validate(self.p)

    def test_check_rejects_broken_data(self):
        broken = [dict(index=8), dict(index=-1), dict(cols=0), dict(file=''), dict(name=' '), dict(id='')]
        for change in broken:
            faces = {'f1': dict(name='А', emotions=[dict(id='e1', name='x', file=self.sheet, cols=4, rows=2, index=0, **{})])}
            faces['f1']['emotions'][0].update(change)
            with self.assertRaises(ValueError):
                check(faces)
        with self.assertRaises(ValueError):
            check({'f1': dict(name='А', emotions=[dict(id='e1', name='x', file=self.sheet), dict(id='e1', name='y', file=self.sheet)])})

    def test_command_reference_is_validated(self):
        self.ev['pages'] = [page('Т', 'none', 0, [dict(type='text', name='А', text='x', face={'id': 'f1', 'emotion': 'e3'})])]
        validate(self.p)
        self.ev['pages'][0]['commands'][0]['face'] = {'id': 'f1', 'emotion': 'zzz'}
        with self.assertRaises(ValueError):
            validate(self.p)
        self.ev['pages'][0]['commands'][0]['face'] = {'id': 'nope', 'emotion': 'e1'}
        with self.assertRaises(ValueError):
            validate(self.p)

    def test_uses_finds_nested_references(self):
        inner = dict(type='text', name='А', text='x', face={'id': 'f1', 'emotion': 'e2'})
        choice = dict(type='choice', name='А', text='?', face={'id': 'f1', 'emotion': 'e1'}, options=[dict(label='Да', commands=[inner]), dict(label='Нет', commands=[])], cancel=[dict(type='text', name='А', text='y', face={'id': 'f1', 'emotion': 'e7'})])
        self.ev['pages'] = [page('Т', 'none', 0, [dict(type='if', condition={}, then=[choice], **{'else': []})])]
        self.assertEqual(uses(self.p), {('f1', 'e1'), ('f1', 'e2'), ('f1', 'e7')})

    def test_face_narrows_the_text(self):
        self.p['dialogue_style'] = {}
        self.p['font_size'] = 20
        self.p.pop('font', None)
        text = ' '.join(['слово'] * 300)
        plain = pages(self.root, self.p, 'А', text)
        with_face = pages(self.root, self.p, 'А', text, None, {'id': 'f1', 'emotion': 'e1'})
        self.assertGreater(sum((len(x['lines']) for x in with_face)), sum((len(x['lines']) for x in plain)))
        self.assertIsNone(plain[0]['face'])
        self.assertEqual(with_face[0]['face']['index'], 0)

    def test_world_passes_face_to_pages(self):
        self.run_text('Привет', {'id': 'f1', 'emotion': 'e6'})
        self.assertEqual(self.world.dialogue[0]['face']['index'], 5)

    def test_scene_draws_face_on_the_chosen_side(self):
        scene = Scene(self.root, self.p)
        self.run_text('Привет', {'id': 'f1', 'emotion': 'e6'})
        state = self.world.view_state()
        left = scene.draw(self.p, state, (960, 540))
        shown = state['dialogue'][0]
        no_face = scene.draw(self.p, dict(state, dialogue=[dict(shown, face=None)]), (960, 540))
        right_page = dict(shown, style=dict(shown['style'], face_side='right'))
        right = scene.draw(self.p, dict(state, dialogue=[right_page]), (960, 540))
        self.assertIsNotNone(ImageChops.difference(left, no_face).getbbox())
        self.assertIsNotNone(ImageChops.difference(left, right).getbbox())
        inside = left.getpixel((96, 432))
        self.assertLessEqual(max((abs(inside[i] - (150, 100, 100)[i]) for i in range(3))), 3)

    def test_missing_file_does_not_crash_drawing(self):
        scene = Scene(self.root, self.p)
        self.run_text('Привет', {'id': 'f1', 'emotion': 'e1'})
        self.p['faces']['f1']['emotions'][0]['file'] = str(Path(self.tmp.name) / 'gone.png')
        self.run_text('Привет', {'id': 'f1', 'emotion': 'e1'})
        scene.draw(self.p, self.world.view_state(), (960, 540))

    def test_faces_and_style_survive_save_and_load(self):
        self.p['dialogue_style'] = {'face_size': 100, 'face_side': 'right'}
        target = Path(self.tmp.name) / 'sub' / 'project.json'
        storage.save(target, self.p)
        loaded = storage.load(target, self.root)
        self.assertEqual(loaded['dialogue_style'], {'face_size': 100, 'face_side': 'right'})
        self.assertEqual(len(loaded['faces']['f1']['emotions']), 8)
        self.assertEqual(loaded['faces']['f1']['emotions'][3]['file'], self.sheet)
