import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from PIL import Image, ImageTk
from editor.conditions import options, var_options, get_key, label, var_label
from editor.modal import wait
from editor.scroll_panel import ScrollPanel, fit_dialog
from support.i18n import _

KINDS = {_('Обычный'): 'item', _('Ключевой (нельзя потерять)'): 'key'}


def simple_use(commands):
    """Разбирает команды использования, если они простые: текст, включить переключатель, прибавить к переменной."""
    text, switch, variable = '', '', None
    for c in commands:
        kind = c.get('type')
        if kind == 'text' and not text and not c.get('name') and 'face' not in c and 'style' not in c:
            text = c.get('text', '')
        elif kind == 'switch' and not switch and c.get('operation') == 'on':
            switch = c.get('flag', '')
        elif kind == 'variable' and variable is None and c.get('operation') == 'add':
            variable = (c.get('var', ''), c.get('value', 1))
        else:
            return None
    return text, switch, variable


def build_use(text, switch, variable):
    commands = []
    if text.strip():
        commands.append(dict(type='text', name='', text=text))
    if switch:
        commands.append(dict(type='switch', flag=switch, operation='on'))
    if variable and variable[0]:
        commands.append(dict(type='variable', var=variable[0], operation='add', value=variable[1]))
    return commands


def thumb(path, size):
    base = Image.new('RGBA', (size, size), (40, 44, 56, 255))
    try:
        if path and os.path.isfile(path):
            picture = Image.open(path).convert('RGBA')
            picture.thumbnail((size, size))
            base.alpha_composite(picture, ((size - picture.width) // 2, (size - picture.height) // 2))
    except Exception:
        pass
    return ImageTk.PhotoImage(base)


def show(a):
    p = a.project
    items = p.setdefault('items', {})
    w = tk.Toplevel(a.window)
    w.title(_('Предметы'))
    fit_dialog(w, 960, 720)
    footer = ttk.Frame(w, padding=8)
    footer.pack(side='bottom', fill='x')
    outer = ttk.Frame(w, padding=10)
    outer.pack(fill='both', expand=True)
    left = ttk.Frame(outer)
    left.pack(side='left', fill='y')
    ttk.Style(w).configure('Items.Treeview', rowheight=44)
    box = ttk.Treeview(left, style='Items.Treeview', show='tree', selectmode='browse', height=12)
    box.column('#0', width=300)
    box.pack(fill='y', expand=True)
    thumbs = {}
    previews = []
    scroll = ScrollPanel(outer)
    scroll.pack(side='left', fill='both', expand=True, padx=(12, 0))
    form = scroll.content
    name = tk.StringVar()
    icon = tk.StringVar()
    kind = tk.StringVar(value=_('Обычный'))
    stack = tk.StringVar(value='99')
    consume = tk.BooleanVar(value=True)
    switch = tk.StringVar(value=_('— нет —'))
    variable = tk.StringVar(value=_('— нет —'))
    amount = tk.StringVar(value='1')
    state = {'key': None, 'custom': None}

    def row(r, text):
        ttk.Label(form, text=text).grid(row=r, column=0, sticky='nw', pady=4, padx=(0, 8))
    row(0, _('Название'))
    ttk.Entry(form, textvariable=name, width=44).grid(row=0, column=1, columnspan=2, sticky='w')
    row(1, _('Описание'))
    description = tk.Text(form, width=44, height=4, wrap='word')
    description.grid(row=1, column=1, columnspan=2, sticky='w', pady=4)
    row(2, _('Иконка (PNG)'))
    ttk.Entry(form, textvariable=icon, width=44).grid(row=2, column=1, sticky='w')

    def choose_icon():
        file = filedialog.askopenfilename(parent=w, filetypes=[(_('Картинка'), '*.png *.jpg *.jpeg *.gif *.webp')])
        if file:
            icon.set(file)
    ttk.Button(form, text=_('Выбрать…'), command=choose_icon).grid(row=2, column=2, padx=4)
    preview = tk.Label(form, bd=1, relief='solid')
    preview.grid(row=0, column=3, rowspan=4, padx=12, sticky='n')

    def show_preview(*_ignored):
        image = thumb(icon.get().strip(), 96)
        previews[:] = [image]
        preview.configure(image=image)
    icon.trace_add('write', show_preview)
    show_preview()
    row(3, _('Тип'))
    ttk.Combobox(form, textvariable=kind, values=list(KINDS), state='readonly', width=30).grid(row=3, column=1, sticky='w')
    row(4, _('Макс. в стопке'))
    ttk.Entry(form, textvariable=stack, width=10).grid(row=4, column=1, sticky='w')
    ttk.Checkbutton(form, text=_('Расходуется при использовании'), variable=consume).grid(row=5, column=1, columnspan=2, sticky='w', pady=4)
    use_box = ttk.LabelFrame(form, text=_('Что происходит при использовании'), padding=6)
    use_box.grid(row=6, column=0, columnspan=3, sticky='we', pady=8)
    ttk.Label(use_box, text=_('Сообщение')).grid(row=0, column=0, sticky='nw')
    message = tk.Text(use_box, width=40, height=3, wrap='word')
    message.grid(row=0, column=1, columnspan=2, sticky='w', pady=2)
    ttk.Label(use_box, text=_('Включить переключатель')).grid(row=1, column=0, sticky='w')
    switch_box = ttk.Combobox(use_box, textvariable=switch, values=options(p), state='readonly', width=36)
    switch_box.grid(row=1, column=1, columnspan=2, sticky='w', pady=2)
    ttk.Label(use_box, text=_('Прибавить к переменной')).grid(row=2, column=0, sticky='w')
    var_box = ttk.Combobox(use_box, textvariable=variable, values=var_options(p), state='readonly', width=28)
    var_box.grid(row=2, column=1, sticky='w', pady=2)
    ttk.Entry(use_box, textvariable=amount, width=6).grid(row=2, column=2, sticky='w', padx=4)
    custom_label = ttk.Label(use_box, text='', wraplength=420, foreground='#a05000')
    custom_label.grid(row=3, column=0, columnspan=3, sticky='w')
    hint = ttk.Label(form, text=_('Без сообщения, переключателя и переменной предмет нельзя использовать из инвентаря.'), wraplength=520)
    hint.grid(row=7, column=0, columnspan=3, sticky='w')

    def refresh(select=None):
        for child in box.get_children():
            box.delete(child)
        thumbs.clear()
        for key, item in items.items():
            thumbs[key] = thumb(item.get('icon', ''), 36)
            box.insert('', 'end', iid=key, text='  ' + item.get('name', key), image=thumbs[key])
        if select in items:
            box.selection_set(select)
        sync()

    def load(event=None):
        sel = box.selection()
        if not sel:
            return
        key = sel[0]
        item = items[key]
        state['key'] = key
        name.set(item.get('name', ''))
        icon.set(item.get('icon', ''))
        kind.set(next((k for k, v in KINDS.items() if v == item.get('kind', 'item')), _('Обычный')))
        stack.set(str(item.get('stack', 99)))
        consume.set(item.get('consume', True))
        description.delete('1.0', 'end')
        description.insert('1.0', item.get('description', ''))
        parsed = simple_use(item.get('on_use', []))
        message.delete('1.0', 'end')
        switch.set(label(p, '') )
        variable.set(var_label(p, ''))
        amount.set('1')
        if parsed is None:
            state['custom'] = item.get('on_use', [])
            custom_label.configure(text=_('Команды использования сложные (%d шт.) и сохранятся как есть. Чтобы заменить их простыми, заполните поля выше и поставьте галочку ниже.') % len(item.get('on_use', [])))
        else:
            state['custom'] = None
            custom_label.configure(text='')
            text, flag, var = parsed
            message.insert('1.0', text)
            switch.set(label(p, flag))
            if var:
                variable.set(var_label(p, var[0]))
                amount.set(str(var[1]))
    box.bind('<<TreeviewSelect>>', load)
    replace = tk.BooleanVar(value=False)
    ttk.Checkbutton(use_box, text=_('Заменить сложные команды простыми'), variable=replace).grid(row=4, column=0, columnspan=3, sticky='w')

    def apply():
        key = state['key']
        if key is None:
            return
        try:
            title = name.get().strip()
            if not title:
                raise ValueError(_('Введите название предмета'))
            limit = int(stack.get().strip())
            if not 1 <= limit <= 999:
                raise ValueError(_('Стопка должна быть от 1 до 999'))
            item = items[key]
            item.update(name=title, description=description.get('1.0', 'end-1c').strip(), icon=icon.get().strip(), kind=KINDS[kind.get()], stack=limit, consume=bool(consume.get()))
            if state['custom'] is None or replace.get():
                flag = get_key(switch.get())
                var_key = get_key(variable.get())
                item['on_use'] = build_use(message.get('1.0', 'end-1c'), flag, (var_key, int(amount.get().strip() or 1)) if var_key else None)
                state['custom'] = None
                replace.set(False)
            a.dirty = True
            refresh(key)
            load()
        except Exception as exc:
            messagebox.showerror(_('Предмет'), str(exc), parent=w)

    def add():
        number = 1
        while 'item_%03d' % number in items:
            number += 1
        title = simpledialog.askstring(_('Новый предмет'), _('Название:'), parent=w)
        if title and title.strip():
            key = 'item_%03d' % number
            items[key] = dict(name=title.strip(), description='', icon='', kind='item', stack=99, consume=True, on_use=[])
            a.dirty = True
            refresh(key)
            load()
        w.grab_set()

    def remove():
        sel = box.selection()
        if not sel:
            return
        key = sel[0]
        from editor.item_usage import find_usage, describe_usage
        places = find_usage(p, key)
        if places and not messagebox.askyesno(_('Предмет'), describe_usage(items[key].get('name', key), places), icon='warning', default='no', parent=w):
            return
        del items[key]
        a.dirty = True
        state['key'] = None
        refresh()

    controls = {}
    for text, command in ((_('Применить'), apply), (_('Добавить предмет'), add), (_('Удалить'), remove), (_('Закрыть'), w.destroy)):
        controls[text] = ttk.Button(footer, text=text, command=command)
        controls[text].pack(side='left', padx=4)
    base_hint = hint.cget('text')
    empty_note = ttk.Label(outer, text=_('Предметов пока нет.\nНажмите «Добавить предмет» внизу.'), justify='center', anchor='center')

    def lock(widget, off):
        for child in widget.winfo_children():
            if isinstance(child, tk.Text):
                child.configure(state='disabled' if off else 'normal')
            elif isinstance(child, ttk.Widget):
                child.state(['disabled' if off else '!disabled'])
            lock(child, off)

    def sync():
        empty = not items
        if empty:
            state['key'] = None
            state['custom'] = None
            for text_widget in (description, message):
                text_widget.configure(state='normal')
                text_widget.delete('1.0', 'end')
            for var, value in ((name, ''), (icon, ''), (stack, '99'), (amount, '1')):
                var.set(value)
            kind.set(_('Обычный'))
            consume.set(True)
            replace.set(False)
            switch.set(label(p, ''))
            variable.set(var_label(p, ''))
            custom_label.configure(text='')
        lock(form, empty)
        for title in (_('Применить'), _('Удалить')):
            controls[title].state(['disabled' if empty else '!disabled'])
        if empty:
            scroll.pack_forget()
            empty_note.pack(side='left', fill='both', expand=True, padx=(12, 0))
        else:
            empty_note.pack_forget()
            if not scroll.winfo_manager():
                scroll.pack(side='left', fill='both', expand=True, padx=(12, 0))
    refresh()
    if items:
        box.selection_set(next(iter(items)))
        load()
    w.update_idletasks()
    need = left.winfo_reqwidth() + form.winfo_reqwidth() + 90
    limit = max(600, w.winfo_screenwidth() - 40)
    width = min(need, limit)
    if w.winfo_width() < width:
        w.geometry('%dx%d' % (width, max(w.winfo_height(), 720)))
    w.minsize(min(width, limit), 480)
    wait(a, w)
