import gettext
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import i18n
from tools import i18n_tool as tool

CODE = """\
from support.i18n import _, ngettext, pgettext


def f(n, name):
    a = _('Файл')
    b = _('Удалить «{0}»?').format(name)
    c = _('Рамка: %.2f×%.2f') % (1, 2)
    d = _('Строка\\nс переносом и "кавычками"')
    e = ngettext('Файл', 'Файлы', n)
    g = pgettext('кнопка', 'Файл')
    return a, b, c, d, e, g
"""


def make_root():
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    (root / 'editor').mkdir()
    (root / 'editor' / 'a.py').write_text(CODE, encoding='utf-8')
    return tmp, root


class Tool(unittest.TestCase):

    def tearDown(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('RPG_LANG', None)
            os.environ.pop('RPG_LOCALEDIR', None)
            i18n.setup(Path('.'), 'ru', None, 'ru')

    def test_extract_finds_all_calls_and_keeps_kinds_apart(self):
        entries = tool.extract_source(CODE, 'editor/a.py')
        got = [(e.ctx, e.msgid, e.plural) for e in entries]
        self.assertIn((None, 'Файл', None), got)
        self.assertIn((None, 'Файл', 'Файлы'), got)
        self.assertIn(('кнопка', 'Файл', None), got)
        self.assertEqual(len(got), 6)
        self.assertEqual(len({e.key for e in entries}), 6)

    def test_po_round_trip(self):
        tmp, root = make_root()
        self.addCleanup(tmp.cleanup)
        entries, errors = tool.extract_project(root)
        self.assertEqual(errors, [])
        entries[('', 'Файл', '')].strs = ['Файл']
        text = tool.write_po(entries, 'uk')
        again = tool.parse_po(text)
        self.assertEqual(list(again), list(entries))
        self.assertEqual(again[('', 'Файл', '')].strs, ['Файл'])
        self.assertEqual(again[('', 'Строка\nс переносом и "кавычками"', '')].msgid, 'Строка\nс переносом и "кавычками"')
        self.assertEqual(tool.write_po(again, 'uk'), text)

    def test_merge_keeps_translations_and_counts(self):
        tmp, root = make_root()
        self.addCleanup(tmp.cleanup)
        fresh, _errors = tool.extract_project(root)
        old = tool.parse_po(tool.write_po(fresh, 'uk'))
        old[('', 'Файл', '')].strs = ['Файл']
        old[('', 'Старая строка', '')] = tool.Entry('Старая строка')
        merged, added, obsolete = tool.merge(fresh, old)
        self.assertEqual((added, obsolete), (0, 1))
        self.assertEqual(merged[('', 'Файл', '')].strs, ['Файл'])
        self.assertNotIn(('', 'Старая строка', ''), merged)

    def test_mo_loads_in_gettext_with_plurals_and_context(self):
        tmp, root = make_root()
        self.addCleanup(tmp.cleanup)
        fresh, _errors = tool.extract_project(root)
        fresh[('', 'Файл', '')].strs = ['Файл (укр)']
        fresh[('', 'Удалить «{0}»?', '')].strs = ['Видалити «{0}»?']
        fresh[('кнопка', 'Файл', '')].strs = ['Кнопка файл']
        fresh[('', 'Файл', 'Файлы')].strs = ['файл', 'файли', 'файлів']
        data, done, problems = tool.catalog(fresh, 'uk')
        self.assertEqual((done, problems), (4, []))
        path = root / 'rpg.mo'
        path.write_bytes(data)
        with open(path, 'rb') as handle:
            catalog = gettext.GNUTranslations(handle)
        self.assertEqual(catalog.gettext('Файл'), 'Файл (укр)')
        self.assertEqual(catalog.gettext('Удалить «{0}»?').format('Дім'), 'Видалити «Дім»?')
        self.assertEqual(catalog.pgettext('кнопка', 'Файл'), 'Кнопка файл')
        self.assertEqual([catalog.ngettext('Файл', 'Файлы', n) for n in (1, 2, 5, 21)], ['файл', 'файли', 'файлів', 'файл'])
        self.assertEqual(catalog.gettext('Нет в каталоге'), 'Нет в каталоге')

    def test_dangerous_translations_are_not_compiled(self):
        tmp, root = make_root()
        self.addCleanup(tmp.cleanup)
        fresh, _errors = tool.extract_project(root)
        fresh[('', 'Удалить «{0}»?', '')].strs = ['Видалити «{0}» і {1}?']
        fresh[('', 'Рамка: %.2f×%.2f', '')].strs = ['Рамка: %.2f']
        data, done, problems = tool.catalog(fresh, 'uk')
        self.assertEqual(done, 0)
        self.assertEqual(len(problems), 2)
        ok = tool.Entry('Привет {0}')
        self.assertIsNone(tool.translation_problem(ok, 'Hello'))
        self.assertIsNone(tool.translation_problem(ok, 'Hello {0}!'))
        self.assertIsNotNone(tool.translation_problem(ok, 'Hello {1}'))
        self.assertIsNone(tool.translation_problem(tool.Entry('100%% {0}'), '100%% {0}'))

    def test_todo_and_import_round_trip(self):
        tmp, root = make_root()
        self.addCleanup(tmp.cleanup)
        tool.cmd_extract(root)
        message = tool.cmd_todo(root, 'uk', 50)
        self.assertIn('выписано 5', message)
        lines = [l for l in (root / '_i18n_todo_uk.txt').read_text(encoding='utf-8').split('\n') if not l.startswith('#') and l.strip()]
        self.assertEqual(len(lines), 5)
        answers = []
        for line in lines:
            code, text = line.split(' | ', 1)
            if text == 'Удалить «{0}»?':
                answers.append(code + ' | Видалити «{0}»?')
            elif text.startswith('Строка'):
                answers.append(code + ' | Рядок\\nз переносом')
            elif text.startswith('Рамка'):
                answers.append(code + ' | Рамка: %.2f×%.2f×%d')
            else:
                answers.append(code + ' | Файл (укр)')
        answers.append('zzzzzz | нет такого кода')
        answer_file = root / 'answers.txt'
        answer_file.write_text('\n'.join(answers) + '\n', encoding='utf-8')
        report = tool.cmd_import(root, 'uk', answer_file)
        self.assertIn('Загружено переводов: 4', report)
        self.assertIn('не совпадают %-поля', report)
        self.assertIn('не распознана', report)
        entries = tool.read_entries(root / 'locales' / 'uk.po')
        self.assertEqual(entries[('', 'Строка\nс переносом и "кавычками"', '')].strs, ['Рядок\nз переносом'])
        self.assertIn('осталось всего 1', tool.cmd_todo(root, 'uk', 50))
        self.assertIn('переведено 4 из 6', tool.cmd_status(root).split('\n')[0])

    def test_edge_whitespace_comes_from_the_original(self):
        self.assertEqual(tool.fix_edges('Авто ', 'Авто'), 'Авто ')
        self.assertEqual(tool.fix_edges('   Скорость', 'Швидкість'), '   Швидкість')
        self.assertEqual(tool.fix_edges('\nВнимание: {0}', 'Увага: {0}'), '\nУвага: {0}')
        self.assertEqual(tool.fix_edges('Слово', '  Слово  '), 'Слово')
        self.assertEqual(tool.fix_edges('Слово', ''), '')

    def test_compile_writes_loadable_catalogs(self):
        tmp, root = make_root()
        self.addCleanup(tmp.cleanup)
        tool.cmd_extract(root)
        po = root / 'locales' / 'en.po'
        entries = tool.read_entries(po)
        entries[('', 'Файл', '')].strs = ['File']
        po.write_text(tool.write_po(entries, 'en'), encoding='utf-8')
        self.assertIn('en: в rpg.mo 1 из 6', tool.cmd_compile(root))
        i18n.setup(root, 'en')
        self.assertEqual(i18n._('Файл'), 'File')

    def test_pseudo_language_via_environment(self):
        tmp, root = make_root()
        self.addCleanup(tmp.cleanup)
        self.assertIn('qq', tool.cmd_pseudo(root))
        env = {'RPG_LANG': 'qq', 'RPG_LOCALEDIR': str(root / '_i18n_pseudo')}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(i18n.setup(root, 'uk'), 'qq')
            self.assertEqual(i18n._('Файл'), '[Файл]')
            self.assertEqual(i18n._('Удалить «{0}»?').format('Х'), '[Удалить «Х»?]')
        with mock.patch.dict(os.environ, {'RPG_LANG': 'не язык'}):
            self.assertEqual(i18n.setup(root, 'en'), 'en')


if __name__ == '__main__':
    unittest.main()
