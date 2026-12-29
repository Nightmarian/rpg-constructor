import tempfile
import unittest
from pathlib import Path

from tools import i18n_scan as scan

SAMPLE = """\
\"\"\"Модуль с русской докстрокой.\"\"\"
import tkinter as tk
from tkinter import messagebox

def build(a, log):
    \"\"\"Русский docstring функции.\"\"\"
    tk.Label(a, text='Масштаб сцены')
    messagebox.showinfo('Готово', 'Сохранено')
    log.info('Сохранён проект')
    raise ValueError('Неверное значение')

def risky(kind, names):
    if kind == 'Диалог':
        pass
    value = names['Герой']
    table = {'Выбор': 1}
    pair = [('speed', 'Скорость px/с')]
    return f'Всего {value} шт.'
"""


class Scanner(unittest.TestCase):

    def found(self):
        return {item['text']: item['category'] for item in scan.scan_source(SAMPLE, 'sample.py')}

    def test_categories(self):
        got = self.found()
        self.assertEqual(got['Масштаб сцены'], 'ui')
        self.assertEqual(got['Готово'], 'ui')
        self.assertEqual(got['Сохранено'], 'ui')
        self.assertEqual(got['Сохранён проект'], 'log')
        self.assertEqual(got['Неверное значение'], 'raise')
        self.assertEqual(got['Диалог'], 'compare')
        self.assertEqual(got['Герой'], 'subscript')
        self.assertEqual(got['Выбор'], 'dict_key')
        self.assertEqual(got['Скорость px/с'], 'other')
        self.assertEqual(got['Всего {} шт.'], 'fstring')

    def test_docstrings_are_ignored(self):
        texts = ' '.join(self.found())
        self.assertNotIn('докстрокой', texts)
        self.assertNotIn('docstring', texts)

    def test_non_russian_strings_are_ignored(self):
        self.assertEqual(scan.scan_source("x = 'hello'\ny = 'Привіт'\n", 'a.py')[0]['text'], 'Привіт')
        self.assertEqual(len(scan.scan_source("x = 'hello'\n", 'a.py')), 0)

    def test_project_scan_skips_service_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in ('editor/a.py', 'tests/t.py', '_backup_patch1/editor/a.py', '.git/x.py'):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("t = 'Привет'\n", encoding='utf-8')
            (root / 'editor' / 'bad.py').write_text('def (:\n', encoding='utf-8')
            result, errors = scan.scan_project(root)
            self.assertEqual(sorted(result), ['editor/a.py'])
            self.assertEqual(len(errors), 1)
            report = scan.write_outputs(root, result, errors)
            self.assertIn('Русских строк: 1', report)
            self.assertTrue((root / '_i18n_strings.tsv').is_file())


if __name__ == '__main__':
    unittest.main()
