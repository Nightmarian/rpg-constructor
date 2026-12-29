import json
import re
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, simpledialog, filedialog
from project import translations as tr
from support.i18n import _

KNOWN = ['en', 'uk', 'ru']
LINE = re.compile(r'^\s*([0-9a-f]{8})\s*\|\s*(.*?)\s*$')


def one_line(text, limit=90):
    flat = str(text).replace('\r', '').replace('\n', ' ⏎ ')
    return flat if len(flat) <= limit else flat[:limit - 1] + '…'


def show(a):
    Window(a)


class Window:

    def __init__(self, a):
        self.a = a
        self.project = a.project
        self.main = self.project.get('main_language') or tr.MAIN
        self.base_lang = self.default_base()
        self.source = tr.collect(self.project)
        self.codes = list(self.source)
        self.current = None
        self.win = tk.Toplevel(a.window)
        self.win.title(_('Переводы'))
        self.win.geometry('1280x740')
        self.win.transient(a.window)
        self.lang = tk.StringVar(value=self.languages()[0])
        self.only = tk.BooleanVar(value=False)
        self.info = tk.StringVar()
        self.build()
        self.refresh()
        self.win.protocol('WM_DELETE_WINDOW', self.close)

    def ensure_main(self):
        main = self.project.get('main_language')
        if main:
            return main
        from support import i18n
        mine = i18n._state.get('language') or tr.MAIN
        if mine != tr.MAIN:
            name = dict(i18n.language_titles()).get(mine, mine)
            if messagebox.askyesno(_('Переводы'), _('Язык интерфейса: {0}. Тексты этого проекта написаны на этом языке?\n\n«Нет» — оригинал на русском.').format(name), parent=self.a.window):
                self.project['main_language'] = mine
                self.a.dirty = True
                return mine
        return tr.MAIN

    def origin_choices(self):
        result = ['ru', 'uk', 'en']
        for lang in list(tr.tables(self.project)) + [self.main]:
            if lang not in result:
                result.append(lang)
        return result

    def change_main(self):
        value = self.origin.get()
        if not value or value == self.main:
            return
        self.commit()
        if not messagebox.askyesno(_('Переводы'), _('Сменить язык оригинала на «{0}»? Введённые переводы останутся, но привязаны к прежним текстам.').format(value), parent=self.win):
            self.origin.set(self.main)
            return
        self.main = value
        self.project['main_language'] = value
        self.a.dirty = True
        values = self.languages()
        self.box['values'] = values
        if self.lang.get() not in values:
            self.lang.set(values[0])
        self.refresh()

    def base_choices(self):
        result = [self.main]
        for lang, table in tr.tables(self.project).items():
            if lang not in result and isinstance(table, dict) and any(str(v).strip() for v in table.values()):
                result.append(lang)
        return result

    def default_base(self):
        from support import i18n
        mine = i18n._state.get('language')
        return mine if mine in self.base_choices() else self.main

    def source_text(self, code):
        if self.base_lang == self.main:
            return self.source[code]
        table = tr.tables(self.project).get(self.base_lang)
        value = str(table.get(code, '')).strip() if isinstance(table, dict) else ''
        return value or self.source[code]

    def change_base(self):
        self.commit()
        self.base_lang = self.base_box.get() or self.main
        self.refresh()

    def languages(self):
        result = []
        for lang in list(tr.tables(self.project)) + KNOWN:
            if lang not in result:
                result.append(lang)
        return result

    def table(self):
        return self.project.setdefault('translations', {}).setdefault(self.lang.get(), {})

    def build(self):
        top = ttk.Frame(self.win, padding=6)
        top.pack(fill='x')
        ttk.Label(top, text=_('Переводить с:')).pack(side='left')
        self.base_box = ttk.Combobox(top, values=self.base_choices(), state='readonly', width=6)
        self.base_box.set(self.base_lang)
        self.base_box.pack(side='left', padx=4)
        self.base_box.bind('<<ComboboxSelected>>', lambda event: self.change_base())
        ttk.Label(top, text='\u2192').pack(side='left', padx=8)
        ttk.Label(top, text=_('Язык перевода:')).pack(side='left')
        self.box = ttk.Combobox(top, textvariable=self.lang, values=self.languages(), state='readonly', width=8)
        self.box.pack(side='left', padx=4)
        self.box.bind('<<ComboboxSelected>>', lambda event: self.change_language())
        ttk.Button(top, text=_('Добавить язык…'), command=self.add_language).pack(side='left')
        ttk.Checkbutton(top, text=_('Только непереведённые'), variable=self.only, command=self.refresh).pack(side='left', padx=12)
        ttk.Label(top, textvariable=self.info).pack(side='right')

        self.font_var = tk.StringVar()
        fontrow = ttk.Frame(self.win, padding=(6, 0))
        fontrow.pack(fill='x')
        ttk.Label(fontrow, text=_('Шрифт для этого языка (пусто = основной):')).pack(side='left')
        ttk.Entry(fontrow, textvariable=self.font_var, state='readonly').pack(side='left', fill='x', expand=True, padx=4)
        ttk.Button(fontrow, text=_('Выбрать…'), command=self.pick_font).pack(side='left')
        ttk.Button(fontrow, text=_('Сбросить'), command=self.clear_font).pack(side='left', padx=3)

        middle = ttk.Frame(self.win)
        middle.pack(fill='both', expand=True, padx=6)
        columns = ('n', 'state', 'src', 'dst')
        self.tree = ttk.Treeview(middle, columns=columns, show='headings', selectmode='browse', height=12)
        for name, title, width in (('n', '№', 40), ('state', '', 30), ('src', _('Оригинал'), 540), ('dst', _('Перевод'), 540)):
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, anchor='w', stretch=name in ('src', 'dst'))
        bar = ttk.Scrollbar(middle, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.pack(side='left', fill='both', expand=True)
        bar.pack(side='right', fill='y')
        self.tree.bind('<<TreeviewSelect>>', self.select)

        edit = ttk.Frame(self.win, padding=6)
        edit.pack(fill='x')
        edit.columnconfigure(0, weight=1, uniform='pane')
        edit.columnconfigure(1, weight=1, uniform='pane')
        left = ttk.LabelFrame(edit, text=_('Оригинал'))
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 4))
        right = ttk.LabelFrame(edit, text=_('Перевод'))
        right.grid(row=0, column=1, sticky='nsew', padx=(4, 0))
        self.src = self.pane(left, False)
        self.dst = self.pane(right, True)

        row = ttk.Frame(self.win, padding=6)
        row.pack(fill='x')
        for text, command in (
            (_('Копировать непереведённое'), self.copy_todo),
            (_('Вставить перевод'), self.paste_done),
            (_('Экспорт в файл…'), self.export_file),
            (_('Импорт из файла…'), self.import_file),
            (_('Убрать устаревшие'), self.drop_outdated),
        ):
            ttk.Button(row, text=text, command=command).pack(side='left', padx=3)
        ttk.Button(row, text=_('Закрыть'), command=self.close).pack(side='right')

    def pane(self, parent, editable):
        holder = ttk.Frame(parent)
        holder.pack(fill='both', expand=True, padx=4, pady=4)
        box = tk.Text(holder, width=10, height=8, wrap='word', undo=editable, state='disabled')
        bar = ttk.Scrollbar(holder, orient='vertical', command=box.yview)
        box.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        box.pack(side='left', fill='both', expand=True)
        return box

    def load_font(self):
        fonts = self.project.get('fonts')
        self.font_var.set(str(fonts.get(self.lang.get(), '')) if isinstance(fonts, dict) else '')

    def pick_font(self):
        path = filedialog.askopenfilename(parent=self.win, filetypes=[(_('Шрифты'), '*.ttf *.otf'), (_('Все файлы'), '*.*')])
        if path:
            self.project.setdefault('fonts', {})[self.lang.get()] = path
            self.a.dirty = True
            self.load_font()

    def clear_font(self):
        fonts = self.project.get('fonts')
        if isinstance(fonts, dict) and fonts.pop(self.lang.get(), None) is not None:
            self.a.dirty = True
        self.load_font()

    def state(self, code, value):
        if not value:
            return ''
        return '✓' if tr.holders_ok(self.source[code], value) else '!'

    def current_value(self, code):
        value = str(self.table().get(code, '')).strip()
        if not value and self.lang.get() == self.main:
            return self.source[code]
        return value

    def update_row(self, code):
        if not self.tree.exists(code):
            return
        value = self.current_value(code)
        number = self.codes.index(code) + 1
        self.tree.item(code, values=(number, self.state(code, value), one_line(self.source_text(code)), one_line(value)))

    def update_info(self):
        done, total, outdated = tr.status(self.project, self.lang.get())
        if self.lang.get() == self.main:
            done = total
        text = _('Переведено {0} из {1}').format(str(done), str(total))
        if outdated:
            text += _(', устаревших {0}').format(str(outdated))
        self.info.set(text)

    def refresh(self):
        table = self.table()
        self.tree.delete(*self.tree.get_children())
        for number, code in enumerate(self.codes, 1):
            value = self.current_value(code)
            if self.only.get() and value:
                continue
            self.tree.insert('', 'end', iid=code, values=(number, self.state(code, value), one_line(self.source_text(code)), one_line(value)))
        self.current = None
        self.fill_editors(None)
        self.load_font()
        self.base_box['values'] = self.base_choices()
        self.update_info()

    def fill_editors(self, code):
        self.src.configure(state='normal')
        self.src.delete('1.0', 'end')
        self.dst.configure(state='normal')
        self.dst.delete('1.0', 'end')
        if code is None:
            self.dst.configure(state='disabled')
        else:
            self.src.insert('1.0', self.source_text(code))
            self.dst.insert('1.0', self.current_value(code))
            self.dst.edit_reset()
            self.dst.focus_set()
        self.src.configure(state='disabled')

    def select(self, event=None):
        self.commit()
        chosen = self.tree.selection()
        self.current = chosen[0] if chosen else None
        self.fill_editors(self.current)

    def commit(self):
        code = self.current
        if code is None or code not in self.source:
            return
        value = self.dst.get('1.0', 'end-1c').strip()
        table = self.table()
        if value == self.current_value(code):
            return
        if self.lang.get() == self.main and value == self.source[code]:
            table.pop(code, None)
            self.a.dirty = True
            self.update_row(code)
            self.update_info()
            return
        if value:
            table[code] = value
            if not tr.holders_ok(self.source[code], value):
                messagebox.showwarning(_('Переводы'), _('В переводе не совпадают метки вида {…} с оригиналом. Строка помечена «!».'), parent=self.win)
        else:
            table.pop(code, None)
        self.a.dirty = True
        self.update_row(code)
        self.update_info()

    def change_language(self):
        self.commit()
        self.refresh()

    def add_language(self):
        self.commit()
        code = simpledialog.askstring(_('Язык'), _('Код языка, например de или pl:'), parent=self.win)
        code = (code or '').strip().lower()
        if not code or code == self.main:
            return
        self.project.setdefault('translations', {}).setdefault(code, {})
        values = list(self.box['values'])
        if code not in values:
            values.append(code)
            self.box['values'] = values
        self.lang.set(code)
        self.refresh()

    def put_clipboard(self, text):
        self.win.clipboard_clear()
        self.win.clipboard_append(text)

    def copy_todo(self):
        self.commit()
        table = self.table()
        lines = []
        for code in self.codes:
            if not self.current_value(code):
                lines.append(code + ' | ' + self.source_text(code).replace('\r', '').replace('\n', '\\n'))
        if not lines:
            messagebox.showinfo(_('Переводы'), _('Всё уже переведено.'), parent=self.win)
            return
        head = _('Переведи тексты после знака «|» с языка «{1}» на язык «{0}». Код слева и метки вида {{…}} не меняй. Ответь в таком же формате: код | перевод.').format(self.lang.get(), self.base_lang)
        self.put_clipboard(head + '\n\n' + '\n'.join(lines))
        messagebox.showinfo(_('Переводы'), _('Скопировано строк: {0}. Отправьте их переводчику или ИИ-помощнику, а ответ вставьте кнопкой «Вставить перевод».').format(str(len(lines))), parent=self.win)

    def apply(self, pairs):
        table = self.table()
        ok = bad = unknown = 0
        for code, value in pairs:
            if code not in self.source:
                unknown += 1
                continue
            value = str(value).strip()
            if not value:
                continue
            if not tr.holders_ok(self.source[code], value):
                bad += 1
                continue
            table[code] = value
            ok += 1
        if ok:
            self.a.dirty = True
        return ok, bad, unknown

    def report(self, ok, bad, unknown):
        self.refresh()
        messagebox.showinfo(_('Переводы'), _('Принято: {0}. Отклонено (не совпали метки): {1}. Неизвестных кодов: {2}.').format(str(ok), str(bad), str(unknown)), parent=self.win)

    def paste_done(self):
        self.commit()
        try:
            text = self.win.clipboard_get()
        except tk.TclError:
            text = ''
        pairs = []
        for line in text.splitlines():
            match = LINE.match(line)
            if match:
                pairs.append((match.group(1), match.group(2).replace('\\n', '\n')))
        if not pairs:
            messagebox.showinfo(_('Переводы'), _('В буфере обмена нет строк вида «код | перевод».'), parent=self.win)
            return
        self.report(*self.apply(pairs))

    def export_file(self):
        self.commit()
        table = self.table()
        name = Path(str(self.a.path)).stem + '.' + self.lang.get() + '.json'
        target = filedialog.asksaveasfilename(parent=self.win, defaultextension='.json', initialfile=name, filetypes=[('JSON', '*.json')])
        if not target:
            return
        strings = {code: dict(src=self.source[code], text=str(table.get(code, ''))) for code in self.codes}
        data = dict(format=1, main_language=self.main, language=self.lang.get(), strings=strings)
        Path(target).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        messagebox.showinfo(_('Переводы'), _('Файл сохранён. Переводчику достаточно заполнить поля «text».'), parent=self.win)

    def import_file(self):
        self.commit()
        path = filedialog.askopenfilename(parent=self.win, filetypes=[('JSON', '*.json')])
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding='utf-8'))
            strings = data['strings']
            lang = str(data.get('language') or self.lang.get()).strip().lower()
            assert isinstance(strings, dict) and lang
        except Exception:
            messagebox.showerror(_('Переводы'), _('Не удалось прочитать файл перевода.'), parent=self.win)
            return
        values = list(self.box['values'])
        if lang not in values and lang != self.main:
            values.append(lang)
            self.box['values'] = values
        self.lang.set(lang)
        pairs = [(code, item.get('text', '') if isinstance(item, dict) else item) for code, item in strings.items()]
        self.report(*self.apply(pairs))

    def drop_outdated(self):
        self.commit()
        table = self.table()
        old = [code for code in table if code not in self.source]
        if not old:
            messagebox.showinfo(_('Переводы'), _('Устаревших строк нет.'), parent=self.win)
            return
        if messagebox.askyesno(_('Переводы'), _('Удалить устаревших строк: {0}?').format(str(len(old))), parent=self.win):
            for code in old:
                table.pop(code, None)
            self.a.dirty = True
            self.refresh()

    def close(self):
        self.commit()
        self.win.destroy()