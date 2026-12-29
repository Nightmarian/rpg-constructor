import copy
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox
from PIL import Image, ImageTk
from engine.dialogue_style import DEFAULTS, resolve, check
from project.schema import validate
from editor.modal import wait
from support.i18n import _

NAMES = {'bottom': _('Снизу'), 'center': _('По центру'), 'top': _('Сверху')}
SIDES = {'left': _('Слева'), 'right': _('Справа')}
NUMBERS = [('height', _('Высота окна (из 540)')), ('margin', _('Отступ от края')), ('border_width', _('Толщина рамки')), ('radius', _('Скругление углов')), ('opacity', _('Непрозрачность окна, %')), ('speed', _('Печать, символов/с (0 — сразу)')), ('face_size', _('Размер аватарки (из 540)'))]
COLORS = [('box_color', _('Цвет окна')), ('border_color', _('Цвет рамки')), ('text_color', _('Цвет текста')), ('name_color', _('Цвет имени'))]

def sample_face(project):
    for face in project.get('faces', {}).values():
        for e in face['emotions']:
            return dict(file=e['file'], cols=e.get('cols', 1), rows=e.get('rows', 1), index=e.get('index', 0))
    return None

def show(a):
    style = resolve(a.project)
    w = tk.Toplevel(a.window)
    w.title(_('Окно диалога'))
    form = ttk.Frame(w, padding=10)
    form.grid(row=0, column=0, sticky='n')
    side = ttk.Frame(w, padding=10)
    side.grid(row=0, column=1, sticky='n')
    values = {}
    ttk.Label(form, text=_('Положение')).grid(row=0, column=0, sticky='w', pady=4)
    values['position'] = tk.StringVar(value=NAMES[style['position']])
    ttk.Combobox(form, textvariable=values['position'], values=list(NAMES.values()), state='readonly', width=18).grid(row=0, column=1, columnspan=2, sticky='w', pady=4)
    ttk.Label(form, text=_('Сторона аватарки')).grid(row=1, column=0, sticky='w', pady=4)
    values['face_side'] = tk.StringVar(value=SIDES[style['face_side']])
    ttk.Combobox(form, textvariable=values['face_side'], values=list(SIDES.values()), state='readonly', width=18).grid(row=1, column=1, columnspan=2, sticky='w', pady=4)
    row = 2
    for key, text in NUMBERS:
        ttk.Label(form, text=text).grid(row=row, column=0, sticky='w', pady=4)
        values[key] = tk.StringVar(value=str(style[key]))
        ttk.Entry(form, textvariable=values[key], width=10).grid(row=row, column=1, sticky='w', pady=4)
        row += 1
    for key, text in COLORS:
        ttk.Label(form, text=text).grid(row=row, column=0, sticky='w', pady=4)
        values[key] = tk.StringVar(value=style[key])
        ttk.Entry(form, textvariable=values[key], width=10).grid(row=row, column=1, sticky='w', pady=4)

        def pick(var=values[key]):
            chosen = colorchooser.askcolor(color=var.get(), parent=w)
            if chosen and chosen[1]:
                var.set(chosen[1])
        ttk.Button(form, text=_('Выбрать…'), command=pick).grid(row=row, column=2, padx=4, pady=4)
        row += 1
    preview = tk.Label(side)
    preview.pack()
    ttk.Label(side, text=_('Так будет выглядеть окно (пример с вариантами ответа; аватарка показывается, если в проекте есть хотя бы одна).'), wraplength=480).pack(pady=6)
    names = {name: key for key, name in NAMES.items()}
    sides = {name: key for key, name in SIDES.items()}

    def collect():
        result = dict(position=names[values['position'].get()], face_side=sides[values['face_side'].get()])
        for key, _ignored in NUMBERS:
            result[key] = int(values[key].get())
        for key, _ignored in COLORS:
            result[key] = values[key].get().strip()
        check(result)
        return result

    def refresh(*_ignored):
        try:
            current = collect()
            image = Image.new('RGB', (480, 270), (52, 70, 92))
            page = dict(name=_('Имя'), lines=[_('Пример текста диалога.'), _('Вторая строка.')], style=dict(DEFAULTS, **current), face=sample_face(a.project))
            a.scene.dialogue(image, a.project, page, dict(labels=[_('Да'), _('Нет'), _('Позже')], index=0))
            photo = ImageTk.PhotoImage(image)
            preview.configure(image=photo)
            preview.image = photo
        except Exception:
            pass
    for var in values.values():
        var.trace_add('write', refresh)

    def reset():
        values['position'].set(NAMES[DEFAULTS['position']])
        values['face_side'].set(SIDES[DEFAULTS['face_side']])
        for key, _ignored in NUMBERS + COLORS:
            values[key].set(str(DEFAULTS[key]))

    def save():
        try:
            current = collect()
            p = copy.deepcopy(a.project)
            p['dialogue_style'] = current
            validate(p)
            a.project['dialogue_style'] = current
            a.dirty = True
            a.invalidate()
            w.destroy()
        except Exception as exc:
            messagebox.showerror(_('Окно диалога'), str(exc), parent=w)
    buttons = ttk.Frame(w, padding=8)
    buttons.grid(row=1, column=0, columnspan=2, sticky='ew')
    ttk.Button(buttons, text=_('Применить'), command=save).pack(side='left', padx=4)
    ttk.Button(buttons, text=_('Как было по умолчанию'), command=reset).pack(side='left', padx=4)
    ttk.Button(buttons, text=_('Отмена'), command=w.destroy).pack(side='right', padx=4)
    refresh()
    wait(a, w)
