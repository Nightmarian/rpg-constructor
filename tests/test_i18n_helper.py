import tempfile
import unittest
from pathlib import Path

from tools import i18n_helper as helper
from tools import i18n_tool as tool

CODE = """\
from support.i18n import _


def f(name):
    return [_('Файл'), _('Удалить «{0}»?').format(name), _('Рамка: %.2f×%.2f') % (1, 2), _('Авто ')]
"""


class SessionTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'editor').mkdir()
        (self.root / 'editor' / 'a.py').write_text(CODE, encoding='utf-8')
        self.session = helper.Session(self.root, 'uk', 150)
        self.session.start()

    def answer(self, translations):
        lines = []
        for line in self.session.own.split('\n'):
            match = tool.TODO_LINE.match(line)
            if match and match.group(2) in translations:
                lines.append(match.group(1) + ' | ' + translations[match.group(2)])
        return '\n'.join(lines) + '\n'

    def test_start_prepares_files_and_first_chunk(self):
        self.assertTrue((self.root / 'locales' / 'uk.po').is_file())
        self.assertTrue((self.root / 'assets' / 'locales' / 'uk' / 'LC_MESSAGES' / 'rpg.mo').is_file())
        self.assertIn('# Переведи на украинский', self.session.own)
        self.assertEqual(self.session.status(), (0, 4))
        self.assertEqual(self.session.remaining, 4)

    def test_own_chunk_and_chat_text_are_ignored(self):
        self.assertIsNone(self.session.handle(self.session.own))
        self.assertIsNone(self.session.handle('Привет! Это просто текст из чата.\nВторая строка'))
        self.assertIsNone(self.session.handle(''))
        self.assertIsNone(self.session.handle('# Переведи на украинский\n112f1b | Что-то'))

    def test_answer_is_imported_compiled_and_next_chunk_prepared(self):
        clip = '```\n' + self.answer({'Файл': 'Файл (укр)', 'Удалить «{0}»?': 'Видалити «{0}»?', 'Авто ': 'Авто'}) + '```\n'
        message = self.session.handle(clip)
        self.assertIn('Принято строк: 3, отклонено: 0. Переведено 3 из 4.', message)
        self.assertIsNone(self.session.handle(clip))
        self.assertEqual(self.session.status(), (3, 4))
        self.assertEqual(self.session.remaining, 1)
        self.assertIn('Рамка', self.session.own)
        self.assertNotIn('Файл', self.session.own)
        entries = tool.read_entries(self.root / 'locales' / 'uk.po')
        self.assertEqual(entries[('', 'Авто ', '')].strs, ['Авто '])

    def test_bad_translation_is_rejected_and_stays_in_the_next_chunk(self):
        message = self.session.handle(self.answer({'Рамка: %.2f×%.2f': 'Рамка: %.2f'}))
        self.assertIn('Принято строк: 0, отклонено: 1', message)
        self.assertIn('Рамка', self.session.own)

    def test_finished_when_everything_is_translated(self):
        translations = {'Файл': 'Файл (укр)', 'Удалить «{0}»?': 'Видалити «{0}»?', 'Авто ': 'Авто', 'Рамка: %.2f×%.2f': 'Рамка: %.2f×%.2f'}
        message = self.session.handle(self.answer(translations))
        self.assertIn('Переведено 4 из 4', message)
        self.assertIn('Всё переведено', message)
        self.assertEqual(self.session.own, '')
        self.assertEqual(self.session.chunk(), '')


if __name__ == '__main__':
    unittest.main()
