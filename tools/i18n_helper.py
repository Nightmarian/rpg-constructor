"""Помощник перевода: одно окно вместо набора .bat-файлов. Запуск: translate.bat (или translate.bat en).

Как работает: программа кладёт в буфер обмена порцию строк «код | текст». Вы вставляете её в чат (Ctrl+V).
Когда ассистент ответит блоком «код | перевод», скопируйте этот блок (кнопка «Копировать» у блока) -
программа сама заметит буфер, загрузит перевод, соберёт каталог (.mo) и положит в буфер следующую порцию.
Python 3.8, Tkinter импортируется только при запуске окна.
"""
import sys
from pathlib import Path

try:
    from tools import i18n_tool as tool
except ImportError:
    import i18n_tool as tool

ROOT = Path(__file__).resolve().parents[1]
HEADER_MARK = '# Переведи'


class Session:
    """Вся логика без окна (проверяется тестами)."""

    def __init__(self, root, lang='uk', limit=150):
        self.root, self.lang, self.limit = Path(root), lang, limit
        self.own = ''
        self.last = ''
        self.remaining = None

    def po_path(self):
        return self.root / 'locales' / (self.lang + '.po')

    def start(self):
        lines = [tool.cmd_extract(self.root), tool.cmd_compile(self.root)]
        self.chunk()
        return '\n'.join(lines)

    def status(self):
        entries = tool.read_entries(self.po_path())
        done = sum(1 for e in entries.values() if e.strs and all(e.strs) and 'fuzzy' not in e.flags)
        return done, len(entries)

    def chunk(self):
        text, count, remaining = tool.todo_text(self.root, self.lang, self.limit)
        self.remaining = remaining
        self.own = text if count else ''
        return self.own

    def is_answer(self, clip):
        known = {e.code for e in tool.read_entries(self.po_path()).values()}
        lines = [l for l in clip.replace('\r\n', '\n').split('\n') if l.strip() and not l.lstrip().startswith(('#', '```'))]
        if not lines:
            return False
        hits = sum(1 for l in lines if tool.TODO_LINE.match(l) and tool.TODO_LINE.match(l).group(1) in known)
        return hits >= 1 and hits >= 0.6 * len(lines)

    def handle(self, clip):
        """Обрабатывает содержимое буфера. None - это не ответ с переводом; иначе текст для журнала."""
        if not clip or clip == self.own or clip == self.last or HEADER_MARK in clip or not self.is_answer(clip):
            return None
        self.last = clip
        taken, _skipped, errors = tool.import_text(self.root, self.lang, clip)
        tool.cmd_compile(self.root)
        self.chunk()
        done, total = self.status()
        lines = ['Принято строк: %d, отклонено: %d. Переведено %d из %d.' % (taken, len(errors), done, total)]
        lines.extend('  ' + e for e in errors[:10])
        lines.append('Следующая порция скопирована в буфер: вставьте её в чат.' if self.own else 'Всё переведено!')
        return '\n'.join(lines)


def run(root=ROOT, lang='uk'):
    import tkinter as tk
    from tkinter import ttk
    holder = {'session': Session(root, lang)}
    win = tk.Tk()
    win.title('Помощник перевода')
    win.geometry('680x430')
    try:
        win.attributes('-topmost', True)
    except tk.TclError:
        pass
    status = tk.StringVar()
    language = tk.StringVar(value=lang)
    size = tk.StringVar(value='150')
    ttk.Label(win, justify='left', padding=8, text='1. Вставьте порцию (Ctrl+V) в чат с ассистентом.\n2. Когда ассистент ответит блоком с переводом, нажмите «Копировать» у этого блока.\n3. Программа сама загрузит перевод, соберёт файл и положит в буфер следующую порцию.').pack(anchor='w')
    ttk.Label(win, textvariable=status, font=('Segoe UI', 11, 'bold'), padding=(8, 0)).pack(anchor='w')
    bar = ttk.Frame(win, padding=8)
    bar.pack(fill='x')
    log = tk.Text(win, height=14, wrap='word')
    log.pack(fill='both', expand=True, padx=8, pady=(0, 8))

    def say(message):
        log.insert('end', message + '\n')
        log.see('end')

    def put(text):
        win.clipboard_clear()
        win.clipboard_append(text)
        win.update()

    def refresh():
        done, total = holder['session'].status()
        status.set('Язык: %s    Переведено %d из %d' % (holder['session'].lang, done, total))

    def copy_chunk():
        session = holder['session']
        chunk = session.chunk()
        if chunk:
            put(chunk)
            say('Порция скопирована в буфер: вставьте её в чат (Ctrl+V).')
        else:
            say('Всё переведено!')
        refresh()

    def begin():
        try:
            session = Session(root, language.get(), int(size.get() or 150))
        except ValueError:
            session = Session(root, language.get())
        holder['session'] = session
        say(session.start())
        copy_chunk()

    def poll():
        try:
            clip = win.clipboard_get()
        except tk.TclError:
            clip = ''
        try:
            message = holder['session'].handle(clip)
        except Exception as exc:
            holder['session'].last = clip
            message = 'Ошибка: %s' % exc
        if message:
            say(message)
            if holder['session'].own:
                put(holder['session'].own)
            refresh()
        win.after(700, poll)

    ttk.Label(bar, text='Язык').pack(side='left')
    box = ttk.Combobox(bar, textvariable=language, values=list(tool.TARGETS), state='readonly', width=4)
    box.pack(side='left', padx=(4, 12))
    box.bind('<<ComboboxSelected>>', lambda e: begin())
    ttk.Label(bar, text='Строк в порции').pack(side='left')
    ttk.Spinbox(bar, from_=20, to=300, increment=10, textvariable=size, width=5).pack(side='left', padx=(4, 12))
    ttk.Button(bar, text='Скопировать порцию ещё раз', command=copy_chunk).pack(side='left', padx=4)
    ttk.Button(bar, text='Обновить строки из кода', command=begin).pack(side='left', padx=4)
    begin()
    poll()
    win.mainloop()
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    return run(ROOT, args[0] if args and args[0] in tool.TARGETS else 'uk')


if __name__ == '__main__':
    sys.exit(main())
