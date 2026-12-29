"""Патч 72: список событий и белая вспышка окна команды.

1. Список событий слева: длинные названия переносятся на следующие строки (до 3, дальше «…»),
   высота строки подстраивается под текст. Treeview заменён на список из холста, selected = a.selected.
2. Окно «Команда»: создаётся скрытым, тема применяется до показа (editor/modal.py показывает окно
   после применения темы), поэтому белой вспышки нет.
Патч идемпотентный. Ничего не пишет, пока не проверит все файлы.
"""
import datetime
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = dict(
    wrap=ROOT / 'editor' / 'text_wrap.py',
    event_list=ROOT / 'editor' / 'event_list.py',
    modal=ROOT / 'editor' / 'modal.py',
    command_ui=ROOT / 'editor' / 'command_ui.py',
    test=ROOT / 'tests' / 'test_text_wrap.py',
)

MODAL_OLD = """    w.transient(previous or a.window)
    w.grab_set()
"""
MODAL_NEW = """    w.transient(previous or a.window)
    if w.state() == 'withdrawn':
        w.deiconify()
        w.wait_visibility()
    w.grab_set()
"""

COMMAND_OLD = """    w = tk.Toplevel(a.window)
    w.title('Команда')
"""
COMMAND_NEW = """    w = tk.Toplevel(a.window)
    w.withdraw()
    w.title('Команда')
"""

TEXT_WRAP = r'''def wrap_text(text, measure, width, max_lines=3):
    """Разбивает текст на строки не шире width пикселей (measure(строка) -> ширина).

    Переносит по словам, слишком длинное слово ломает по буквам, а если строк
    больше max_lines, последнюю обрезает и ставит «…».
    """
    width = max(20, int(width))
    lines = []
    line = ''
    for word in str(text).split():
        while measure(word) > width:
            cut = len(word)
            while cut > 1 and measure(word[:cut]) > width:
                cut -= 1
            if line:
                lines.append(line)
                line = ''
            lines.append(word[:cut])
            word = word[cut:]
        if not word:
            continue
        candidate = line + ' ' + word if line else word
        if measure(candidate) <= width:
            line = candidate
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and measure(last + '\u2026') > width:
            last = last[:-1]
        lines[-1] = last.rstrip() + '\u2026'
    return lines or ['']
'''

EVENT_LIST = r'''import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from PIL import ImageTk
from project.schema import active_page
from editor.graphics_ui import preview
from editor.event_ui import show
from editor.text_wrap import wrap_text

THUMB = 44
PAD = 6
MIN_ROW = 54
MAX_LINES = 3
SCROLLBAR = 18
FALLBACK = dict(field='#ffffff', fg='#000000', select='#3399ff', selected='#ffffff', bg='#f0f0f0')


class EventList:

    def __init__(self, a, parent):
        self.a = a
        self.photos = []
        self.entries = []
        self.rows = []
        self.drawn_width = 0
        self.frame = ttk.Frame(parent, width=240, padding=6)
        self.frame.pack(side='left', fill='y')
        self.frame.pack_propagate(False)
        ttk.Label(self.frame, text='События текущей карты').pack(anchor='w')
        self.query = tk.StringVar()
        ttk.Entry(self.frame, textvariable=self.query).pack(fill='x', pady=6)
        ttk.Button(self.frame, text='Открыть выбранное', command=self.edit).pack(side='bottom', fill='x', pady=5)
        holder = ttk.Frame(self.frame)
        holder.pack(fill='both', expand=True)
        self.scrollbar = ttk.Scrollbar(holder, orient='vertical')
        self.scrollbar.pack(side='right', fill='y')
        self.tree = tk.Canvas(holder, highlightthickness=0, borderwidth=0, takefocus=1, yscrollincrement=27, yscrollcommand=self.scrollbar.set)
        self.tree.pack(side='left', fill='both', expand=True)
        self.scrollbar.configure(command=self.tree.yview)
        self.font = self.pick_font()
        self.tree.bind('<Button-1>', self.click)
        self.tree.bind('<Double-1>', lambda e: self.edit())
        self.tree.bind('<MouseWheel>', self.wheel)
        self.tree.bind('<Configure>', self.resized)
        self.tree.bind('<Up>', lambda e: self.step(-1))
        self.tree.bind('<Down>', lambda e: self.step(1))
        self.query.trace_add('write', lambda *_: self.refresh())
        self.refresh()

    def pick_font(self):
        style = ttk.Style()
        for name in ('Events.Treeview', 'Treeview'):
            spec = style.lookup(name, 'font')
            if spec:
                try:
                    return tkfont.Font(root=self.tree, font=spec)
                except tk.TclError:
                    pass
        return tkfont.nametofont('TkDefaultFont')

    def colors(self):
        result = dict(FALLBACK)
        found = getattr(getattr(self.a, 'theme', None), 'colors', None)
        if found:
            result.update({key: found[key] for key in FALLBACK if key in found})
        return result

    def refresh(self):
        if not self.tree.winfo_exists():
            return
        a = self.a
        self.photos = []
        self.entries = []
        needle = self.query.get().casefold()
        for i, e in enumerate(a.world.map['events'], 1):
            name = e.get('name', e['id'])
            caption = f"{i}. {name} ({e['x']}, {e['y']})"
            if needle not in (caption + ' ' + e['id']).casefold():
                continue
            pg = active_page(e, a.world.flags, a.world.self_flags, a.world.map_id + ':' + e['id']) or (e['pages'][0] if e['pages'] else None)
            try:
                photo = ImageTk.PhotoImage(preview(a.project, pg, (THUMB, THUMB))) if pg else None
            except Exception:
                photo = None
            if photo:
                self.photos.append(photo)
            self.entries.append((e, caption, photo))
        self.draw()

    def canvas_width(self):
        width = self.tree.winfo_width()
        return width if width > 1 else 240 - 12 - SCROLLBAR

    def draw(self):
        c = self.tree
        colors = self.colors()
        width = self.canvas_width()
        self.drawn_width = width
        top = c.canvasy(0)
        c.delete('all')
        c.configure(background=colors['field'])
        self.rows = []
        line_height = self.font.metrics('linespace')
        selected = self.a.selected
        y = 0
        for e, caption, photo in self.entries:
            x = PAD + (THUMB + PAD if photo else 0)
            lines = wrap_text(caption, self.font.measure, width - x - PAD, MAX_LINES)
            height = max(MIN_ROW, len(lines) * line_height + 2 * PAD)
            chosen = e['id'] == selected
            c.create_rectangle(0, y, width, y + height, fill=colors['select'] if chosen else colors['field'], outline='')
            c.create_line(0, y + height - 1, width, y + height - 1, fill=colors['bg'])
            middle = y + height / 2
            if photo:
                c.create_image(PAD, middle, image=photo, anchor='w')
            c.create_text(x, middle, text='\n'.join(lines), anchor='w', justify='left', fill=colors['selected'] if chosen else colors['fg'], font=self.font)
            self.rows.append((y, y + height, e))
            y += height
        total = max(y, 1)
        c.configure(scrollregion=(0, 0, width, total))
        c.yview_moveto(top / total)

    def resized(self, event):
        if abs(event.width - self.drawn_width) > 2:
            self.draw()

    def wheel(self, event):
        self.tree.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        return 'break'

    def row_at(self, y):
        y = self.tree.canvasy(y)
        return next((e for top, bottom, e in self.rows if top <= y < bottom), None)

    def click(self, event):
        self.tree.focus_set()
        e = self.row_at(event.y)
        if e is not None:
            self.choose(e)

    def choose(self, e):
        a = self.a
        if a.playing or a.job or a.modal:
            return
        a.selected = e['id']
        t = a.world.map['tile_size']
        a.cx = (e['x'] + 0.5) * t - a.canvas.winfo_width() / a.zoom / 2
        a.cy = (e['y'] + 0.5) * t - a.canvas.winfo_height() / a.zoom / 2
        a.cache = None
        self.draw()

    def step(self, delta):
        ids = [e['id'] for _, _, e in self.rows]
        if ids:
            current = ids.index(self.a.selected) if self.a.selected in ids else (-1 if delta > 0 else len(ids))
            index = max(0, min(len(ids) - 1, current + delta))
            self.choose(self.rows[index][2])
            self.see(index)
        return 'break'

    def see(self, index):
        top, bottom, _ = self.rows[index]
        total = self.rows[-1][1]
        view_top = self.tree.canvasy(0)
        view_height = self.tree.winfo_height()
        if top < view_top:
            self.tree.yview_moveto(top / total)
        elif bottom > view_top + view_height:
            self.tree.yview_moveto((bottom - view_height) / total)

    def edit(self):
        a = self.a
        if a.playing or a.job or a.modal:
            return
        e = next((e for e in a.world.map['events'] if e['id'] == a.selected), None)
        if e:
            show(a, e['x'], e['y'])
            a.invalidate()
'''

TEST = r'''import unittest

from editor.text_wrap import wrap_text


def measure(text):
    return len(text) * 10


class WrapText(unittest.TestCase):

    def test_short_text_stays_on_one_line(self):
        self.assertEqual(wrap_text('1. Дверь (3, 4)', measure, 200), ['1. Дверь (3, 4)'])

    def test_long_text_goes_to_next_lines_by_words(self):
        lines = wrap_text('1. Очень длинное название события (3, 4)', measure, 150, 5)
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(measure(line) <= 150 for line in lines))
        self.assertEqual(' '.join(lines), '1. Очень длинное название события (3, 4)')

    def test_long_word_is_split_by_letters(self):
        lines = wrap_text('Абвгдеёжзийклмнопрстуфх', measure, 100, 5)
        self.assertTrue(all(measure(line) <= 100 for line in lines))
        self.assertEqual(''.join(lines), 'Абвгдеёжзийклмнопрстуфх')

    def test_too_many_lines_end_with_ellipsis(self):
        lines = wrap_text('слово ' * 40, measure, 100, 3)
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[-1].endswith('\u2026'))
        self.assertTrue(all(measure(line) <= 100 for line in lines))

    def test_empty_text(self):
        self.assertEqual(wrap_text('', measure, 100), [''])

    def test_tiny_width_does_not_hang(self):
        self.assertTrue(wrap_text('Абв', measure, 1, 3))


if __name__ == '__main__':
    unittest.main()
'''


def read(path):
    return path.read_text(encoding='utf-8') if path.is_file() else None


def function_text(text, header):
    start = text.find(header)
    if start < 0:
        return None
    end = text.find('\ndef ', start + len(header))
    return text[start:end if end >= 0 else len(text)]


def main():
    plan = {}
    notes = []

    old = read(FILES['modal'])
    if old is None:
        print('Не найден editor/modal.py')
        return 1
    if 'wait_visibility' in old:
        notes.append('уже было: modal.py')
    elif old.count(MODAL_OLD) == 1:
        plan['modal'] = old.replace(MODAL_OLD, MODAL_NEW)
        notes.append('изменено: modal.py')
    else:
        print('modal.py отличается от ожидаемого, ничего не записано.')
        return 1

    old = read(FILES['command_ui'])
    if old is None:
        print('Не найден editor/command_ui.py')
        return 1
    if COMMAND_NEW in old:
        notes.append('уже было: command_ui.py')
    elif old.count(COMMAND_OLD) == 1:
        body = function_text(old, 'def edit(a, p, old=None):')
        if body is None or 'wait(a, w)' not in body or COMMAND_OLD not in body:
            print('В edit() окна «Команда» нет wait(a, w): скрытое окно не показалось бы. Ничего не записано.')
            return 1
        plan['command_ui'] = old.replace(COMMAND_OLD, COMMAND_NEW)
        notes.append('изменено: command_ui.py')
    else:
        print('command_ui.py отличается от ожидаемого, ничего не записано.')
        return 1

    old = read(FILES['event_list'])
    if old is None:
        print('Не найден editor/event_list.py')
        return 1
    if 'wrap_text' in old:
        notes.append('уже было: event_list.py')
    elif all(marker in old for marker in ('class EventList:', "ttk.Treeview(self.frame, show='tree'", 'def edit(self):')):
        plan['event_list'] = EVENT_LIST
        notes.append('заменено: event_list.py')
    else:
        print('event_list.py отличается от ожидаемого, ничего не записано.')
        return 1

    if read(FILES['wrap']) != TEXT_WRAP:
        plan['wrap'] = TEXT_WRAP
        notes.append('записано: text_wrap.py')
    if read(FILES['test']) != TEST:
        plan['test'] = TEST
        notes.append('записано: tests/test_text_wrap.py')

    if not plan:
        print('Патч уже применён, менять нечего.')
        return 0
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    backup = ROOT / ('_backup_patch72_' + stamp)
    for key in plan:
        path = FILES[key]
        if path.is_file():
            target = backup / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    for key, content in plan.items():
        FILES[key].parent.mkdir(parents=True, exist_ok=True)
        FILES[key].write_text(content, encoding='utf-8')
    print('\n'.join(notes))
    print('Готово. Бэкап:', backup.name)
    return 0


if __name__ == '__main__':
    sys.exit(main())
