"""Патч 70: окно «Крупные спрайты» по макету.

- убрана кнопка «Размещение всем спрайтам персонажа» и функция place_all;
- колонки с одинаковыми отступами, кнопки списков прижаты к низу (не обрезаются в низком окне);
- ползунки вкладок растягиваются по ширине;
- размер окна подбирается через fit_dialog, как в окне аватарок;
- новый тест tests/test_portraits_layout.py.
Патч идемпотентный: повторный запуск ничего не меняет.
"""
import datetime
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / 'editor' / 'portraits_ui.py'
TEST = ROOT / 'tests' / 'test_portraits_layout.py'

IMPORT_OLD = """from engine.portraits import check, count_uses, render, source, SPRITE_FILTERS, DIM_DEFAULT, COLOR
"""
IMPORT_NEW = """from engine.portraits import check, count_uses, render, source, SPRITE_FILTERS, DIM_DEFAULT, COLOR
from editor.scroll_panel import fit_dialog
"""

GEOMETRY_OLD = """    w.title('Крупные спрайты')
    w.geometry('1220x800')
"""
GEOMETRY_NEW = """    w.title('Крупные спрайты')
    fit_dialog(w, 1220, 831)
"""

FRAMES_OLD = """    left = ttk.Frame(w, padding=8)
    left.pack(side='left', fill='y')
    mid = ttk.Frame(w, padding=8)
    mid.pack(side='left', fill='y')
    right = ttk.Frame(w, padding=8)
    right.pack(side='left', fill='both', expand=True)
"""
FRAMES_NEW = """    left = ttk.Frame(w)
    left.pack(side='left', fill='y', padx=(12, 14), pady=12)
    mid = ttk.Frame(w)
    mid.pack(side='left', fill='y', padx=(14, 14), pady=12)
    right = ttk.Frame(w)
    right.pack(side='left', fill='both', expand=True, padx=(14, 12), pady=12)
"""

LISTS_OLD = """    ttk.Label(left, text='Персонажи').pack(anchor='w')
    char_list = tk.Listbox(left, width=24, height=20, exportselection=False)
    char_list.pack(fill='y', expand=True)
    ttk.Label(mid, text='Спрайты персонажа (★ — основной)').pack(anchor='w')
    pose_list = tk.Listbox(mid, width=30, height=20, exportselection=False)
    pose_list.pack(fill='y', expand=True)
"""
LISTS_NEW = """    ttk.Label(left, text='Персонажи').pack(anchor='w', pady=(0, 4))
    char_list = tk.Listbox(left, width=24, height=20, exportselection=False)
    char_list.pack(fill='both', expand=True)
    ttk.Label(mid, text='Спрайты персонажа (★ — основной)').pack(anchor='w', pady=(0, 4))
    pose_list = tk.Listbox(mid, width=30, height=20, exportselection=False)
    pose_list.pack(fill='both', expand=True)
"""

BUTTONS_OLD = """    for text, command in (('Добавить', add_char), ('Переименовать', rename_char), ('Удалить', delete_char)):
        ttk.Button(left, text=text, command=command).pack(fill='x', pady=2)
    for text, command in (('Добавить файлы…', add_poses), ('Переименовать', rename_pose), ('Сделать основным', make_main), ('Удалить', delete_pose)):
        ttk.Button(mid, text=text, command=command).pack(fill='x', pady=2)
"""
BUTTONS_NEW = """    for text, command in reversed((('Добавить', add_char), ('Переименовать', rename_char), ('Удалить', delete_char))):
        ttk.Button(left, text=text, command=command).pack(side='bottom', fill='x', pady=3, before=char_list)
    for text, command in reversed((('Добавить файлы…', add_poses), ('Переименовать', rename_pose), ('Сделать основным', make_main), ('Удалить', delete_pose))):
        ttk.Button(mid, text=text, command=command).pack(side='bottom', fill='x', pady=3, before=pose_list)
"""

SLIDER_OLD = """        scale.grid(row=row, column=1, sticky='w')
        value.grid(row=row, column=2, padx=6)
        return scale
"""
SLIDER_NEW = """        scale.grid(row=row, column=1, sticky='we')
        value.grid(row=row, column=2, padx=6)
        tab.columnconfigure(1, weight=1)
        return scale
"""

PLACE_ALL_FUNC = """    def place_all():
        pose = current_pose()
        cid = current_char()
        if pose is None:
            return
        for s in chars[cid]['poses']:
            s['x'] = pose.get('x', 0.5)
            s['y'] = pose.get('y', 1.0)
            s['scale'] = pose.get('scale', 0.8)
        if changed():
            load_pose()

"""
PLACE_ALL_BUTTON = """    ttk.Button(row, text='Размещение всем спрайтам персонажа', command=place_all).grid(row=1, column=0, columnspan=4, sticky='ew', padx=2, pady=2)
"""

REPLACE = [
    ('импорт fit_dialog', IMPORT_OLD, IMPORT_NEW),
    ('размер окна', GEOMETRY_OLD, GEOMETRY_NEW),
    ('колонки', FRAMES_OLD, FRAMES_NEW),
    ('списки', LISTS_OLD, LISTS_NEW),
    ('кнопки списков', BUTTONS_OLD, BUTTONS_NEW),
    ('ползунки', SLIDER_OLD, SLIDER_NEW),
]
REMOVE = [('кнопка «Размещение всем…»', PLACE_ALL_BUTTON), ('функция place_all', PLACE_ALL_FUNC)]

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

    def test_list_buttons_are_packed_before_the_lists(self):
        self.assertIn('before=char_list', self.text)
        self.assertIn('before=pose_list', self.text)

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
            print('Не найден фрагмент «%s». Файл отличается от ожидаемого, ничего не записано.' % name)
            return 1
    for name, old in REMOVE:
        if old in text:
            text = text.replace(old, '')
            report.append('удалено: ' + name)
        else:
            report.append('уже было: ' + name)
    if 'place_all' in text:
        print('После правки в файле всё ещё есть place_all, ничего не записано.')
        return 1
    new_test = not TEST.is_file() or TEST.read_text(encoding='utf-8') != TEST_SOURCE
    if text == original and not new_test:
        print('Патч уже применён, менять нечего.')
        return 0
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    backup = ROOT / ('_backup_patch70_' + stamp)
    backup.mkdir(parents=True, exist_ok=True)
    (backup / 'editor').mkdir(exist_ok=True)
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
