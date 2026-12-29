import copy
import tkinter as tk
from tkinter import ttk, font as tkfont, messagebox
from editor.command_ui import edit, MAX_CHOICES
from editor.command_view_model import build_rows, max_depth
from support.i18n import _
_KEEP = object()
PARALLEL_OK = ('sound', 'show_image', 'show_video', 'hide_image', 'text', 'choice', 'hide_hero', 'show_hero', 'fade_out', 'fade_in', 'switch', 'self_switch', 'variable', 'comment', 'separator')
BLANK_TEXT = _('◆   (двойной щелчок — добавить команду)')

class CommandTree:

    def __init__(self, parent, a, p):
        self.a = a
        self.p = p
        self.items = []
        self.lookup = {}
        self.records = {}
        self.pending = None
        self.last_width = 0
        self.frame = ttk.Frame(parent)
        bar = ttk.Frame(self.frame)
        bar.pack(side='bottom', fill='x', pady=3)
        buttons = [(_('Добавить'), self.add), (_('Изменить'), self.change), (_('Копировать'), self.copy), (_('Вырезать'), self.cut), (_('Вставить'), self.paste), (_('Удалить'), self.delete), (_('Выше'), lambda: self.move(-1)), (_('Ниже'), lambda: self.move(1))]
        for column in range(4):
            bar.columnconfigure(column, weight=1, uniform='commands')
        for number, (text, fn) in enumerate(buttons):
            ttk.Button(bar, text=text, command=fn).grid(row=number // 4, column=number % 4, sticky='ew', padx=3, pady=2)
        area = ttk.Frame(self.frame)
        area.pack(fill='both', expand=True)
        self.font = tkfont.Font(root=self.frame, font=('Segoe UI', 10))
        self.bold = tkfont.Font(root=self.frame, font=('Segoe UI', 10, 'bold'))
        ttk.Style(self.frame).configure('Commands.Treeview', rowheight=max(34, self.font.metrics('linespace') + 10), font=self.font)
        self.tree = ttk.Treeview(area, show='tree', selectmode='browse', style='Commands.Treeview')
        self.tree.column('#0', width=260, minwidth=120, stretch=False)
        xbar = ttk.Scrollbar(area, orient='horizontal', command=self.tree.xview)
        xbar.pack(side='bottom', fill='x')
        ybar = ttk.Scrollbar(area, orient='vertical', command=self.tree.yview)
        ybar.pack(side='right', fill='y')
        self.tree.configure(xscrollcommand=xbar.set, yscrollcommand=ybar.set)
        self.tree.pack(fill='both', expand=True)
        for tag, opts in [('even', dict(background='#f1f4f8')), ('odd', dict(background='#ffffff')), ('branch', dict(background='#dce8f5', foreground='#193755')), ('note', dict(foreground='#657450')), ('and', dict(background='#ffcf8a', foreground='#5a2d00')), ('linked', dict(background='#fff0d2', foreground='#3a2a10')), ('blank', dict(foreground='#8a94a3')), ('comment', dict(background='#ffe14d', foreground='#3d2b00', font=self.bold))]:
            self.tree.tag_configure(tag, **opts)
        self.menu = tk.Menu(self.tree, tearoff=False)
        for title, fn in [(_('Вставить команду…  (Enter)'), self.add), (_('Изменить'), self.change), (None, None), (_('Вырезать  (Ctrl+X)'), self.cut), (_('Копировать  (Ctrl+C)'), self.copy), (_('Вставить  (Ctrl+V)'), self.paste), (None, None), (_('Удалить  (Delete)'), self.delete)]:
            if title is None:
                self.menu.add_separator()
            else:
                self.menu.add_command(label=title, command=fn)
        self.tree.bind('<Button-1>', self.click, add='+')
        self.tree.bind('<Double-1>', self.double_click)
        self.tree.bind('<Button-3>', self.popup)
        self.tree.bind('<Return>', lambda e: self.add())
        self.tree.bind('<Delete>', lambda e: self.delete())
        self.tree.bind('<Control-KeyPress>', self.control_key)
        self.tree.bind('<Configure>', self.resize)
        self.frame.bind('<Destroy>', self.destroy, add='+')

    def destroy(self, event):
        if event.widget is self.frame and self.pending is not None:
            try:
                self.frame.after_cancel(self.pending)
            except Exception:
                pass
            self.pending = None

    def resize(self, event):
        if abs(event.width - self.last_width) < 2:
            return
        self.last_width = event.width
        if self.pending is not None:
            self.frame.after_cancel(self.pending)
        self.pending = self.frame.after(80, self.reflow)

    def reflow(self):
        self.pending = None
        if self.frame.winfo_exists():
            self.refresh()

    def set(self, items):
        self.items = items
        self.refresh(focus=None, keep_scroll=False)

    def refresh(self, focus=_KEEP, keep_scroll=True, blank=None):
        selected = self.tree.selection()
        previous = self.records.get(selected[0]) if selected else None
        if focus is _KEEP:
            if previous and previous.get('blank'):
                blank, focus = previous['items'], None
            else:
                focus = previous['items'] if previous and previous['branch'] else previous['command'] if previous else None
        explicit = focus is not None or blank is not None
        opened = {key: bool(self.tree.tk.getboolean(self.tree.item(key, 'open'))) for key in self.records if self.tree.exists(key)}
        scroll = self.tree.yview()[0] if keep_scroll else 0
        width = max(120 + 20 * max_depth(self.items), self.tree.winfo_width() - 4)
        self.tree.column('#0', width=width, stretch=False)
        rows = build_rows(self.items, self.p, width, self.font.measure)
        self.tree.delete(*self.tree.get_children())
        self.lookup = {}
        self.records = {}
        restore = None
        top_blank = None
        lists = [(self.items, '')]
        for row in rows:
            key = row['key']
            self.tree.insert(row['parent'], 'end', iid=key, text=row['text'], open=opened.get(key, True), tags=('comment' if row['command'] is not None and row['command']['type'] == 'comment' else 'and' if row['command'] is not None and row['command']['type'] == 'parallel' else row['tag'],))
            self.lookup[key] = (row['items'], row['index'], row['branch'])
            self.records[key] = row
            if row['branch']:
                lists.append((row['items'], key))
            if restore is None and focus is not None and (row['branch'] and row['items'] is focus or (not row['branch'] and row['command'] is focus)):
                restore = key
        for items, parent in lists:
            key = 'b' + parent
            self.tree.insert(parent, 'end', iid=key, text=BLANK_TEXT, open=False, tags=('blank',))
            self.lookup[key] = (items, len(items), False)
            self.records[key] = dict(key=key, parent=parent, items=items, index=len(items), branch=False, command=None, tag='blank', owner=key, blank=True)
            if not parent:
                top_blank = key
            if restore is None and blank is not None and items is blank:
                restore = key
        found = restore is not None
        if restore is None:
            restore = top_blank
        if restore:
            self.tree.selection_set(restore)
            self.tree.focus(restore)
        self.tree.yview_moveto(scroll)
        if restore and explicit and found:
            self.tree.see(restore)
        if hasattr(self.a, 'theme'):
            self.a.theme.apply_window(self.frame)

    def selected(self):
        return self.lookup.get(self.tree.selection()[0]) if self.tree.selection() else None

    def spot(self):
        selection = self.selected()
        if selection is None:
            return self.items, len(self.items)
        items, i, branch = selection
        return items, (len(items) if branch else i)

    def settle(self, items, index):
        if index < len(items):
            self.refresh(focus=items[index])
        else:
            self.refresh(focus=None, blank=items)

    def all_commands(self):
        stack = [self.items]
        while stack:
            listing = stack.pop()
            for c in listing:
                yield c
                if c['type'] == 'choice':
                    for option in c['options']:
                        stack.append(option['commands'])
                    if c.get('cancel') is not None:
                        stack.append(c['cancel'])
                elif c['type'] == 'if':
                    stack.append(c['then'])
                    stack.append(c['else'])
                elif c['type'] == 'interactive':
                    for layer in c['layers']:
                        stack.append(layer['commands'])
                elif c['type'] == 'parallel':
                    stack.append(c['commands'])

    def find_option(self, branch_items):
        for c in self.all_commands():
            if c['type'] == 'choice':
                for k, option in enumerate(c['options']):
                    if option['commands'] is branch_items:
                        return c, k
        return None

    def block_error(self, items, new, skip=None):
        if not any((c['type'] == 'parallel' and c['commands'] is items for c in self.all_commands())):
            return None
        if any((c['type'] not in PARALLEL_OK for c in new)):
            return _('В блок «Одновременно» нельзя класть «Если», «Ожидание», «Переход», другой блок и «И». Можно: текст или выбор, звук, картинку, видео, героя, затемнение, переключатели, переменные.')
        kinds = [x['type'] for k, x in enumerate(items) if k != skip] + [c['type'] for c in new]
        if sum((1 for k in kinds if k in ('text', 'choice'))) > 1:
            return _('В блоке «Одновременно» может быть только один текст или выбор.')
        return None

    def refuse(self, message):
        messagebox.showinfo(_('Блок «Одновременно»'), message, parent=self.frame.winfo_toplevel())

    def click(self, event):
        row = self.tree.identify_row(event.y)
        if not row:
            self.refresh(focus=None)
            self.tree.focus_set()
            return 'break'
        return None

    def double_click(self, event):
        if self.tree.identify_row(event.y):
            self.change()
        else:
            self.add()
        return 'break'

    def popup(self, event):
        row = self.tree.identify_row(event.y)
        if row in self.records:
            self.tree.selection_set(row)
            self.tree.focus(row)
        self.tree.focus_set()
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()
        return 'break'

    def control_key(self, e):
        action = {67: self.copy, 86: self.paste, 88: self.cut}.get(e.keycode)
        if action:
            action()
            return 'break'
        return None

    def add(self):
        items, position = self.spot()
        c = edit(self.a, self.p)
        if c:
            error = self.block_error(items, [c])
            if error:
                self.refuse(error)
                return
            items.insert(position, c)
            self.settle(items, position + 1)

    def change(self):
        selected = self.selected()
        if not selected or selected[2]:
            return
        items, i, _ignored = selected
        if i >= len(items):
            self.add()
            return
        c = edit(self.a, self.p, items[i])
        if c:
            error = self.block_error(items, [c], skip=i)
            if error:
                self.refuse(error)
                return
            items[i] = c
            self.refresh(focus=c)

    def copy(self):
        selected = self.selected()
        if not selected:
            return
        items, i, branch = selected
        if branch:
            found = self.find_option(items)
            if found:
                c, k = found
                self.a.command_clip = dict(kind='variant', option=copy.deepcopy(c['options'][k]))
            else:
                self.a.command_clip = dict(kind='commands', items=copy.deepcopy(items))
        elif i < len(items):
            self.a.command_clip = dict(kind='commands', items=[copy.deepcopy(items[i])])

    def cut(self):
        selected = self.selected()
        if selected and (not selected[2]) and selected[1] < len(selected[0]):
            self.copy()
            self.delete()

    def paste(self):
        clip = getattr(self.a, 'command_clip', None)
        if not isinstance(clip, dict):
            return
        if clip.get('kind') == 'variant':
            selected = self.selected()
            found = self.find_option(selected[0]) if selected and selected[2] else None
            if found is None:
                messagebox.showinfo(_('Вставка'), _('Вариант ответа вставляется после выбранной строки «ВАРИАНТ …».'), parent=self.frame.winfo_toplevel())
                return
            c, k = found
            if len(c['options']) >= MAX_CHOICES:
                messagebox.showinfo(_('Вставка'), _('В выборе может быть не больше {0} вариантов.').format(str(MAX_CHOICES)), parent=self.frame.winfo_toplevel())
                return
            c['options'].insert(k + 1, copy.deepcopy(clip['option']))
            self.refresh(focus=c)
            return
        new = copy.deepcopy(clip.get('items') or [])
        if not new:
            return
        items, position = self.spot()
        error = self.block_error(items, new)
        if error:
            self.refuse(error)
            return
        items[position:position] = new
        self.settle(items, position + len(new))

    def delete(self):
        selected = self.selected()
        if selected and (not selected[2]) and selected[1] < len(selected[0]):
            items, i, _ignored = selected
            items.pop(i)
            self.settle(items, i)

    def move(self, delta):
        selected = self.selected()
        if selected and (not selected[2]):
            items, i, _ignored = selected
            if i < len(items) and 0 <= i + delta < len(items):
                c = items[i]
                items[i], items[i + delta] = (items[i + delta], items[i])
                self.refresh(focus=c)
