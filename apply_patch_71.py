"""Патч 71 (после патча 70, размер окна не трогает): окно «Крупные спрайты».

- оба списка теперь в одной сетке: одинаковая высота, кнопки начинаются на одной линии;
- тест tests/test_portraits_layout.py обновлён.
Патч идемпотентный: повторный запуск ничего не меняет.
"""
import datetime
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / 'editor' / 'portraits_ui.py'
TEST = ROOT / 'tests' / 'test_portraits_layout.py'

FRAMES_OLD = """    left = ttk.Frame(w)
    left.pack(side='left', fill='y', padx=(12, 14), pady=12)
    mid = ttk.Frame(w)
    mid.pack(side='left', fill='y', padx=(14, 14), pady=12)
    right = ttk.Frame(w)
    right.pack(side='left', fill='both', expand=True, padx=(14, 12), pady=12)
"""
FRAMES_NEW = """    cols = ttk.Frame(w)
    cols.pack(side='left', fill='y', padx=(12, 14), pady=12)
    cols.columnconfigure(1, minsize=28)
    cols.rowconfigure(1, weight=1)
    right = ttk.Frame(w)
    right.pack(side='left', fill='both', expand=True, padx=(14, 12), pady=12)
"""

LISTS_OLD = """    ttk.Label(left, text='Персонажи').pack(anchor='w', pady=(0, 4))
    char_list = tk.Listbox(left, width=24, height=20, exportselection=False)
    char_list.pack(fill='both', expand=True)
    ttk.Label(mid, text='Спрайты персонажа (★ — основной)').pack(anchor='w', pady=(0, 4))
    pose_list = tk.Listbox(mid, width=30, height=20, exportselection=False)
    pose_list.pack(fill='both', expand=True)
"""
LISTS_NEW = """    ttk.Label(cols, text='Персонажи').grid(row=0, column=0, sticky='w', pady=(0, 4))
    char_list = tk.Listbox(cols, width=24, height=20, exportselection=False)
    char_list.grid(row=1, column=0, sticky='nsew')
    ttk.Label(cols, text='Спрайты персонажа (★ — основной)').grid(row=0, column=2, sticky='w', pady=(0, 4))
    pose_list = tk.Listbox(cols, width=30, height=20, exportselection=False)
    pose_list.grid(row=1, column=2, sticky='nsew')
"""

BUTTONS_OLD = """    for text, command in reversed((('Добавить', add_char), ('Переименовать', rename_char), ('Удалить', delete_char))):
        ttk.Button(left, text=text, command=command).pack(side='bottom', fill='x', pady=3, before=char_list)
    for text, command in reversed((('Добавить файлы…', add_poses), ('Переименовать', rename_pose), ('Сделать основным', make_main), ('Удалить', delete_pose))):
        ttk.Button(mid, text=text, command=command).pack(side='bottom', fill='x', pady=3, before=pose_list)
"""
BUTTONS_NEW = """    for number, (text, command) in enumerate((('Добавить', add_char), ('Переименовать', rename_char), ('Удалить', delete_char))):
        ttk.Button(cols, text=text, command=command).grid(row=2 + number, column=0, sticky='ew', pady=3)
    for number, (text, command) in enumerate((('Добавить файлы…', add_poses), ('Переименовать', rename_pose), ('Сделать основным', make_main), ('Удалить', delete_pose))):
        ttk.Button(cols, text=text, command=command).grid(row=2 + number, column=2, sticky='ew', pady=3)
"""

REPLACE = [
    ('колонки', FRAMES_OLD, FRAMES_NEW),
    ('списки', LISTS_OLD, LISTS_NEW),
    ('кнопки списков', BUTTONS_OLD, BUTTONS_NEW),
]

TEST_SOURCE = """import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'editor' / 'portraits_ui.py'


class PortraitsLayout(unittest.TestCase):

    def setUp(self):
        self.text = SOURCE.read_text(encoding='utf-8')

    def test_source_compiles(self):
        ast.parse(self.text)

    def test_place_all_button_is_gone(self):
        self.assertNotIn('place_all', self.text)
        self.assertNotIn('Размещение всем', self.text)

    def test_other_placement_buttons_remain(self):
        for label in ('Слева', 'По центру', 'Справа', 'Низ экрана', 'Отзеркалить'):
            self.assertIn(label, self.text)

    def test_both_lists_share_one_row_so_they_have_equal_height(self):
        self.assertIn('char_list.grid(row=1, column=0, sticky=\\'nsew\\')', self.text)
        self.assertIn('pose_list.grid(row=1, column=2, sticky=\\'nsew\\')', self.text)
        self.assertIn('cols.rowconfigure(1, weight=1)', self.text)

    def test_buttons_of_both_columns_start_on_the_same_row(self):
        self.assertEqual(self.text.count('grid(row=2 + number, column='), 2)
        self.assertIn('grid(row=2 + number, column=0', self.text)
        self.assertIn('grid(row=2 + number, column=2', self.text)

    def test_no_widget_mixes_pack_and_grid_in_one_parent(self):
        tree = ast.parse(self.text)
        used = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ('pack', 'grid'):
                target = node.func.value
                if isinstance(target, ast.Call) and target.args and isinstance(target.args[0], ast.Name):
                    used.setdefault(target.args[0].id, set()).add(node.func.attr)
        for parent, managers in used.items():
            self.assertEqual(len(managers), 1, parent)


if __name__ == '__main__':
    unittest.main()
"""


def main():
    if not TARGET.is_file():
        print('Не найден', TARGET)
        return 1
    text = TARGET.read_text(encoding='utf-8')
    original = text
    report = []
    if 'place_all' in text:
        print('В файле ещё есть place_all: сначала примените патч 70. Ничего не записано.')
        return 1
    for name, old, new in REPLACE:
        if new in text:
            report.append('уже было: ' + name)
        elif old in text:
            if text.count(old) != 1:
                print('Фрагмент «%s» найден несколько раз, патч остановлен.' % name)
                return 1
            text = text.replace(old, new)
            report.append('изменено: ' + name)
        else:
            print('Не найден фрагмент «%s». Файл отличается от ожидаемого (нужен патч 70), ничего не записано.' % name)
            return 1
    new_test = not TEST.is_file() or TEST.read_text(encoding='utf-8') != TEST_SOURCE
    if text == original and not new_test:
        print('Патч уже применён, менять нечего.')
        return 0
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    backup = ROOT / ('_backup_patch71_' + stamp)
    (backup / 'editor').mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, backup / 'editor' / TARGET.name)
    if TEST.is_file():
        (backup / 'tests').mkdir(exist_ok=True)
        shutil.copy2(TEST, backup / 'tests' / TEST.name)
    if text != original:
        TARGET.write_text(text, encoding='utf-8')
    TEST.parent.mkdir(exist_ok=True)
    TEST.write_text(TEST_SOURCE, encoding='utf-8')
    print('\n'.join(report))
    print('Готово. Бэкап:', backup.name)
    return 0


if __name__ == '__main__':
    sys.exit(main())
