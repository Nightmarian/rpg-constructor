import unittest
from pathlib import Path
from project import storage
from engine.world import World

TEXT = {'type': 'text', 'name': 'Тест', 'text': 'Привет'}
TEXT2 = {'type': 'text', 'name': 'Тест', 'text': 'Ещё одна реплика'}
IMAGE = {'type': 'show_image', 'file': 'picture.png'}
AND = {'type': 'and'}
HIDE = {'type': 'hide_image'}
FLAG = {'type': 'switch', 'flag': 'done', 'operation': 'on'}


class AndCommand(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.w = World(self.root, self.p)
        self.w.event_key = self.w.map_id + ':test'

    def run_commands(self, commands):
        self.w.pending = [dict(c) for c in commands]
        self.w.advance()

    def close_page(self):
        self.w.page_started = -1000000000.0
        self.w.interact()

    def close_dialogue(self):
        while self.w.dialogue:
            self.close_page()

    def test_text_then_image(self):
        self.run_commands([TEXT, AND, IMAGE])
        self.assertTrue(self.w.dialogue)
        self.assertEqual(len(self.w.images), 1)
        self.close_dialogue()
        self.assertEqual(self.w.images, [])

    def test_image_then_text(self):
        self.run_commands([IMAGE, AND, TEXT])
        self.assertTrue(self.w.dialogue)
        self.assertEqual(len(self.w.images), 1)
        self.close_dialogue()
        self.assertEqual(self.w.images, [])

    def test_commands_after_the_pair_still_run(self):
        self.run_commands([IMAGE, AND, TEXT, FLAG])
        self.assertNotIn('done', self.w.flags)
        self.close_dialogue()
        self.assertTrue(self.w.flags.get('done'))

    def test_image_stays_for_the_next_text_until_hide(self):
        self.run_commands([TEXT, AND, IMAGE, TEXT2, HIDE, FLAG])
        self.assertEqual(len(self.w.images), 1)
        self.close_page()
        self.assertTrue(self.w.dialogue)
        self.assertEqual(len(self.w.images), 1)
        self.close_page()
        self.assertEqual(self.w.images, [])
        self.assertTrue(self.w.flags.get('done'))

    def test_image_is_removed_when_the_event_ends(self):
        self.run_commands([TEXT, AND, IMAGE, TEXT2])
        self.close_page()
        self.assertEqual(len(self.w.images), 1)
        self.close_page()
        self.assertEqual(self.w.images, [])

    def test_hide_works_at_once(self):
        self.run_commands([IMAGE, HIDE, FLAG])
        self.assertEqual(self.w.images, [])
        self.assertTrue(self.w.flags.get('done'))

    def test_two_texts_at_once_are_rejected(self):
        with self.assertRaises(ValueError):
            self.run_commands([TEXT, AND, TEXT])

    def test_and_without_next_command_is_rejected(self):
        with self.assertRaises(ValueError):
            self.run_commands([IMAGE, AND])


if __name__ == '__main__':
    unittest.main()
