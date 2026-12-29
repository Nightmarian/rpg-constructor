import ast
import tempfile
import unittest
from pathlib import Path

from tools import i18n_wrap as wrap

SAMPLE = """\
def make(a, name, n, items):
    out = []
    out.append('Масштаб сцены')
    out.append('Удалить локацию «' + name + '» вместе с событиями?')
    out.append('Размер: ' + str(n) + ' клеток.' + ('да' if n else 'нет'))
    out.append('Рамка: %.2f×%.2f' % (1.0, 2.5))
    out.append('Привет {литерал}' + name)
    out.append(a.root + '/Иконка')
    out.append(items['Герой'])
    out.append({'Выбор': 1}['Выбор'])
    out.append('ц')
    return out
"""

FSTRING = """\
def make(n, name, items):
    return [f'Кадр {n:03d} из {len(items)}: {name!r}', f'Просто текст', f'Скобки {{ {name} }}']
"""


def run_source(source, call):
    scope = {}
    exec(compile(source, '<test>', 'exec'), scope)
    return scope['make'](*call)


class Wrap(unittest.TestCase):

    def test_behaviour_is_unchanged_without_catalog(self):
        class A:
            root = 'корень'
        call = (A, 'Дом', 7, {'Герой': 'Вася', 'Выбор': 1})
        new, info = wrap.transform(SAMPLE, 's.py')
        self.assertIn('from support.i18n import _', new)
        self.assertEqual(run_source(new, call), run_source(SAMPLE, call))
        ast.parse(new, feature_version=(3, 8))

    def test_results(self):
        new, info = wrap.transform(SAMPLE, 's.py')
        self.assertIn("_('Масштаб сцены')", new)
        self.assertIn("_('Удалить локацию «{0}» вместе с событиями?').format(name)", new)
        self.assertIn("_('Размер: {0} клеток.{1}').format(str(n), _('да') if n else _('нет'))", new)
        self.assertIn("_('Рамка: %.2f×%.2f') % (1.0, 2.5)", new)
        self.assertIn("_('Привет {{литерал}}{0}').format(name)", new)
        self.assertIn("items['Герой']", new)
        self.assertIn("'ц'", new)
        self.assertNotIn("_('ц')", new)
        reasons = [reason for _line, reason, _text in info['skipped']]
        self.assertIn('ключ данных', reasons)

    def test_idempotent(self):
        once, _info = wrap.transform(SAMPLE, 's.py')
        twice, info = wrap.transform(once, 's.py')
        self.assertEqual(once, twice)
        self.assertEqual(sum(info['wrapped'].values()), 0)

    @unittest.skipUnless(wrap.FSTRING_OK, 'нужен Python 3.12+')
    def test_fstrings(self):
        new, info = wrap.transform(FSTRING, 's.py')
        self.assertIn("_('Кадр {0:03d} из {1}: {2!r}').format(n, len(items), name)", new)
        self.assertIn("_('Просто текст')", new)
        items = [1, 2]
        self.assertEqual(run_source(new, (5, 'Дом', items)), run_source(FSTRING, (5, 'Дом', items)))

    def test_log_paths_and_data_calls_are_skipped(self):
        source = "def f(log, p, d):\n    log.info('Сохранён проект')\n    q = p / 'Папка'\n    d.get('Ключ')\n    p.startswith('Начало')\n"
        new, info = wrap.transform(source, 's.py')
        self.assertEqual(new, source)

    def test_get_default_is_wrapped_but_key_is_not(self):
        source = "def f(d, k):\n    return d.get('Ключ', 'Как в проекте'), d.get(k, 'Слой')\n"
        new, info = wrap.transform(source, 's.py')
        self.assertIn("d.get('Ключ', _('Как в проекте'))", new)
        self.assertIn("d.get(k, _('Слой'))", new)

    def test_restore_returns_original_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'editor').mkdir()
            path = root / 'editor' / 'a.py'
            original = "X = 'Привет'\n".encode('utf-8')
            path.write_bytes(original)
            wrap.run(root, wrap.resolve(root, []), apply=True, stamp='20260101_000000')
            self.assertNotEqual(path.read_bytes(), original)
            self.assertEqual(wrap.restore(root), (1, '_backup_wrap_20260101_000000'))
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(wrap.restore(root / 'editor'), (0, ''))

    def test_pragma_and_docstring(self):
        source = '"""Русская докстрока."""\n\ndef f():\n    """Ещё докстрока."""\n    return "Метка"  # noi18n\n'
        new, _info = wrap.transform(source, 's.py')
        self.assertEqual(new, source)

    def test_throwaway_underscore_is_renamed(self):
        source = ("def make(items, cb=lambda _: 1, *_a):\n    total = [1 for _ in items]\n    for _ in items:\n        pass\n"
                  "    def inner(a, _):\n        return 'Тест'\n    return ['Привет', len(total), cb(0), inner(1, 2)]\n")
        new, info = wrap.transform(source, 's.py')
        self.assertEqual(info['renamed'], 4)
        self.assertNotIn('for _ in', new)
        self.assertNotIn('lambda _:', new)
        self.assertIn("_('Привет')", new)
        self.assertEqual(run_source(new, ([1, 2],)), run_source(source, ([1, 2],)))

    def test_hard_conflict_skips_file(self):
        for source in ("try:\n    pass\nexcept ValueError as _:\n    pass\nX = 'Привет'\n", "def _():\n    pass\nX = 'Привет'\n", "f(_=1)\nX = 'Привет'\n"):
            new, info = wrap.transform(source, 's.py')
            self.assertEqual(new, source)
            self.assertTrue(info['conflict'])

    def test_already_translated_underscore_is_not_renamed(self):
        source = "from support.i18n import _\nX = _('Привет')\nY = 'Мир'\n"
        new, info = wrap.transform(source, 's.py')
        self.assertIn("_('Привет')", new)
        self.assertIn("Y = _('Мир')", new)
        self.assertEqual(info['renamed'], 0)

    def test_import_goes_after_docstring_and_imports(self):
        source = '"""Док."""\nimport os\nfrom pathlib import (\n    Path,\n)\n\nX = "Привет"\n'
        new, _info = wrap.transform(source, 's.py')
        lines = new.split('\n')
        self.assertEqual(lines.index('from support.i18n import _'), 5)
        self.assertIn("X = _(\"Привет\")", new)

    def test_nested_and_multiline(self):
        source = "def f(a, b):\n    return ('Файл «' +\n            a + '» не найден' +\n            (' (' + b + ')' if b else ''))\n"
        new, _info = wrap.transform(source, 's.py')
        ast.parse(new)
        self.assertEqual(run_source(source.replace('def f', 'def make'), ('x', 'y')), run_source(new.replace('def f', 'def make'), ('x', 'y')))
        self.assertEqual(run_source(source.replace('def f', 'def make'), ('x', '')), run_source(new.replace('def f', 'def make'), ('x', '')))

    def test_apply_keeps_crlf_makes_backup_and_dry_run_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'editor').mkdir()
            path = root / 'editor' / 'a.py'
            original = "import os\r\nX = 'Привет'\r\n".encode('utf-8')
            path.write_bytes(original)
            report = wrap.run(root, wrap.resolve(root, []))
            self.assertEqual(path.read_bytes(), original)
            self.assertIn('проверка', report)
            report = wrap.run(root, wrap.resolve(root, []), apply=True, stamp='t')
            data = path.read_bytes()
            self.assertIn(b'\r\n', data)
            self.assertNotIn(b'\r\r', data)
            self.assertIn("_('Привет')".encode('utf-8'), data)
            self.assertEqual((root / '_backup_wrap_t' / 'editor' / 'a.py').read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
