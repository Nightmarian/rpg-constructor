import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from editor.modal import wait
from support.i18n import _

OP_NAMES = {'=': '==', '≠': '!=', '>': '>', '≥': '>=', '<': '<', '≤': '<='}
OP_SYMBOLS = {value: key for key, value in OP_NAMES.items()}

def options(p):
    return [_('— нет —')] + [key + ' — ' + name for key, name in p['switches'].items()]

def var_options(p):
    return [_('— нет —')] + [key + ' — ' + name for key, name in p.get('variables', {}).items()]

def get_key(value):
    return '' if value == _('— нет —') else value.split(' — ', 1)[0]

def label(p, key):
    return key + ' — ' + p['switches'][key] if key in p['switches'] else _('— нет —')

def var_label(p, key):
    variables = p.get('variables', {})
    return key + ' — ' + variables[key] if key in variables else _('— нет —')

def item_options(p):
    return [_('— нет —')] + [key + ' — ' + item.get('name', key) for key, item in p.get('items', {}).items()]

def item_label(p, key):
    items = p.get('items', {})
    return key + ' — ' + items[key].get('name', key) if key in items else _('— нет —')

class Condition:

    def __init__(self, parent, p, value=None):
        value = value or {}
        self.p = p
        self.frame = ttk.LabelFrame(parent, text=_('Условия страницы'), padding=5)
        self.frame.columnconfigure(0, weight=1)
        self.frame.columnconfigure(1, weight=0)
        self.switch = tk.StringVar(value=label(p, value.get('switch', '')))
        self.value = tk.StringVar(value=_('ВКЛ') if value.get('value', True) else _('ВЫКЛ'))
        self.local = tk.StringVar(value=value.get('self', '') or '—')
        self.local_value = tk.StringVar(value=_('ВКЛ') if value.get('self_value', True) else _('ВЫКЛ'))
        self.var = tk.StringVar(value=var_label(p, value.get('var', '')))
        self.op = tk.StringVar(value=OP_SYMBOLS.get(value.get('op', '>='), '≥'))
        self.var_value = tk.StringVar(value=str(value.get('var_value', 0)))
        ttk.Label(self.frame, text=_('Общий переключатель')).grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 2))
        self.box = ttk.Combobox(self.frame, textvariable=self.switch, values=options(p), state='readonly', width=1)
        self.box.grid(row=1, column=0, sticky='ew', padx=(0, 5))
        self.value_box = ttk.Combobox(self.frame, textvariable=self.value, values=[_('ВКЛ'), _('ВЫКЛ')], state='readonly', width=6)
        self.value_box.grid(row=1, column=1, sticky='e')
        ttk.Label(self.frame, text=_('Локальный переключатель')).grid(row=2, column=0, columnspan=2, sticky='w', pady=(5, 2))
        self.local_box = ttk.Combobox(self.frame, textvariable=self.local, values=['—', 'A', 'B', 'C', 'D'], state='readonly', width=1)
        self.local_box.grid(row=3, column=0, sticky='ew', padx=(0, 5))
        self.local_value_box = ttk.Combobox(self.frame, textvariable=self.local_value, values=[_('ВКЛ'), _('ВЫКЛ')], state='readonly', width=6)
        self.local_value_box.grid(row=3, column=1, sticky='e')
        ttk.Label(self.frame, text=_('Переменная (число)')).grid(row=4, column=0, columnspan=2, sticky='w', pady=(5, 2))
        self.var_box = ttk.Combobox(self.frame, textvariable=self.var, values=var_options(p), state='readonly', width=1)
        self.var_box.grid(row=5, column=0, sticky='ew', padx=(0, 5))
        compare = ttk.Frame(self.frame)
        compare.grid(row=5, column=1, sticky='e')
        self.op_box = ttk.Combobox(compare, textvariable=self.op, values=list(OP_NAMES), state='readonly', width=3)
        self.op_box.pack(side='left')
        ttk.Entry(compare, textvariable=self.var_value, width=8).pack(side='left', padx=(3, 0))
        self.item = tk.StringVar(value=item_label(p, value.get('item', '')))
        self.item_op = tk.StringVar(value=OP_SYMBOLS.get(value.get('item_op', '>='), '≥'))
        self.item_value = tk.StringVar(value=str(value.get('item_value', 1)))
        ttk.Label(self.frame, text=_('Предмет (количество)')).grid(row=6, column=0, columnspan=2, sticky='w', pady=(5, 2))
        self.item_box = ttk.Combobox(self.frame, textvariable=self.item, values=item_options(p), state='readonly', width=1)
        self.item_box.grid(row=7, column=0, sticky='ew', padx=(0, 5))
        item_compare = ttk.Frame(self.frame)
        item_compare.grid(row=7, column=1, sticky='e')
        ttk.Combobox(item_compare, textvariable=self.item_op, values=list(OP_NAMES), state='readonly', width=3).pack(side='left')
        ttk.Entry(item_compare, textvariable=self.item_value, width=8).pack(side='left', padx=(3, 0))

    def get(self):
        result = dict(switch=get_key(self.switch.get()), value=self.value.get() == _('ВКЛ'), **{'self': '' if self.local.get() == '—' else self.local.get(), 'self_value': self.local_value.get() == _('ВКЛ')})
        key = get_key(self.var.get())
        if key:
            result.update(var=key, op=OP_NAMES[self.op.get()], var_value=int(self.var_value.get().strip() or 0))
        item_key = get_key(self.item.get())
        if item_key:
            result.update(item=item_key, item_op=OP_NAMES[self.item_op.get()], item_value=int(self.item_value.get().strip() or 0))
        return result

    def refresh(self):
        self.box['values'] = options(self.p)
        self.var_box['values'] = var_options(self.p)
        self.item_box['values'] = item_options(self.p)

def manage(a, p):
    w = tk.Toplevel(a.window)
    w.title(_('Общие переключатели'))
    box = tk.Listbox(w, width=60, height=12)
    box.pack(padx=10, pady=10)

    def refresh():
        box.delete(0, 'end')
        [box.insert('end', item) for item in options(p)[1:]]

    def add():
        name = simpledialog.askstring(_('Переключатель'), _('Понятное название:'), parent=w)
        if name:
            n = 1
            while f'sw_{n:03}' in p['switches']:
                n += 1
            p['switches'][f'sw_{n:03}'] = name
            refresh()
        w.grab_set()

    def rename():
        if not box.curselection():
            return
        key = get_key(box.get(box.curselection()[0]))
        name = simpledialog.askstring(_('Название'), _('Новое название:'), initialvalue=p['switches'][key], parent=w)
        if name:
            p['switches'][key] = name
            refresh()
        w.grab_set()
    bar = ttk.Frame(w)
    bar.pack(pady=8)
    for text, fn in [(_('Добавить переключатель'), add), (_('Переименовать'), rename), (_('Закрыть'), w.destroy)]:
        ttk.Button(bar, text=text, command=fn).pack(side='left', padx=5)
    refresh()
    wait(a, w)

def manage_variables(a, p):
    variables = p.setdefault('variables', {})
    w = tk.Toplevel(a.window)
    w.title(_('Переменные'))
    box = tk.Listbox(w, width=60, height=12)
    box.pack(padx=10, pady=10)
    ttk.Label(w, text=_('Числовые переменные. В начале игры и после сброса исполнения все равны 0.')).pack()

    def refresh():
        box.delete(0, 'end')
        [box.insert('end', item) for item in var_options(p)[1:]]

    def add():
        name = simpledialog.askstring(_('Переменная'), _('Понятное название:'), parent=w)
        if name and name.strip():
            n = 1
            while f'var_{n:03}' in variables:
                n += 1
            variables[f'var_{n:03}'] = name.strip()
            a.dirty = True
            refresh()
        w.grab_set()

    def rename():
        if not box.curselection():
            return
        key = get_key(box.get(box.curselection()[0]))
        name = simpledialog.askstring(_('Название'), _('Новое название:'), initialvalue=variables[key], parent=w)
        if name and name.strip():
            variables[key] = name.strip()
            a.dirty = True
            refresh()
        w.grab_set()

    def remove():
        if not box.curselection():
            return
        key = get_key(box.get(box.curselection()[0]))
        if any(("'" + key + "'") in str(m['events']) for m in p['maps'].values()):
            messagebox.showinfo(_('Переменная'), _('Переменная используется в событиях. Сначала уберите её из команд и условий.'), parent=w)
            w.grab_set()
            return
        del variables[key]
        a.dirty = True
        refresh()
        w.grab_set()
    bar = ttk.Frame(w)
    bar.pack(pady=8)
    for text, fn in [(_('Добавить переменную'), add), (_('Переименовать'), rename), (_('Удалить'), remove), (_('Закрыть'), w.destroy)]:
        ttk.Button(bar, text=text, command=fn).pack(side='left', padx=5)
    refresh()
    wait(a, w)
