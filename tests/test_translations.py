import copy
import types
import unittest

from project import translations as tr

HELLO = 'Привет, {var_001}!'
PROJECT = {
    'items': {'item_001': {'name': 'Ключ', 'description': 'Открывает дверь'}},
    'maps': {'a': {'events': [{'pages': [{'commands': [
        {'type': 'text', 'name': 'Аня', 'text': HELLO},
        {'type': 'comment', 'text': 'не для игры'},
        {'type': 'choice', 'name': '', 'text': 'Идём?',
         'options': [{'label': 'Да', 'commands': [{'type': 'text', 'name': '', 'text': 'Вперёд'}]}, {'label': 'Нет', 'commands': []}],
         'cancel': [{'type': 'text', 'name': '', 'text': 'Ладно'}]},
        {'type': 'if', 'condition': {}, 'then': [{'type': 'text', 'name': 'Аня', 'text': HELLO}], 'else': []},
    ]}]}]}},
    'translations': {'en': {}},
}


def with_english():
    p = copy.deepcopy(PROJECT)
    p['translations'] = {'en': {tr.key(HELLO): 'Hello, {var_001}!', tr.key('Да'): '  '}}
    return p


class Translations(unittest.TestCase):
    def test_key_is_stable(self):
        self.assertEqual(len(tr.key('a')), 8)
        self.assertEqual(tr.key('Да'), tr.key('Да'))
        self.assertNotEqual(tr.key('Да'), tr.key('Нет'))

    def test_collect_texts(self):
        found = tr.collect(PROJECT)
        self.assertEqual(set(found.values()), {'Аня', HELLO, 'Идём?', 'Да', 'Нет', 'Вперёд', 'Ладно', 'Ключ', 'Открывает дверь'})
        self.assertEqual(len(found), 9)

    def test_translate_and_fallback(self):
        p = with_english()
        self.assertEqual(tr.translate(p, 'en', HELLO), 'Hello, {var_001}!')
        self.assertEqual(tr.translate(p, 'en', 'Нет'), 'Нет')
        self.assertEqual(tr.translate(p, 'en', 'Да'), 'Да')
        self.assertEqual(tr.translate(p, 'uk', HELLO), HELLO)
        self.assertEqual(tr.translate(p, None, HELLO), HELLO)

    def test_placeholders(self):
        self.assertTrue(tr.holders_ok('Привет, {var_001}', 'Hello {var_001}'))
        self.assertTrue(tr.holders_ok('{var_001} {item_002}', '{item_002} / {var_001}'))
        self.assertFalse(tr.holders_ok('{var_001}', 'Hello'))
        self.assertFalse(tr.holders_ok('Привет', '{var_002}'))

    def test_choose_language(self):
        p = with_english()
        self.assertEqual(tr.choose(p, 'auto', 'en'), 'en')
        self.assertEqual(tr.choose(p, 'auto', 'uk'), 'ru')
        self.assertEqual(tr.choose(p, 'auto', 'ru'), 'ru')
        self.assertEqual(tr.choose(p, 'en', 'ru'), 'en')
        self.assertEqual(tr.choose(p, 'ru', 'en'), 'ru')
        self.assertEqual(tr.choose(PROJECT, 'auto', 'en'), 'ru')

    def test_status(self):
        self.assertEqual(tr.status(with_english(), 'en'), (1, 9, 0))

    def test_world_uses_translation(self):
        try:
            from engine.world import World
        except ImportError:
            self.skipTest('engine.world is unavailable')
        fake = types.SimpleNamespace(language='en', project=with_english())
        self.assertEqual(World.tr(fake, HELLO), 'Hello, {var_001}!')
        fake.language = None
        self.assertEqual(World.tr(fake, HELLO), HELLO)


if __name__ == '__main__':
    unittest.main()
