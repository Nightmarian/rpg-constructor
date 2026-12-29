import uuid
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from project.schema import page
from editor.assets_ui import choose
from editor.modal import wait
from support.i18n import _

def lever(a, x, y):
    if any(((e['x'], e['y']) == (x, y) for e in a.world.map['events'])):
        messagebox.showinfo(_('Клетка занята'), _('Сначала удалите или измените существующее событие.'), parent=a.window)
        return
    name = simpledialog.askstring(_('Простой рычаг'), _('Название рычага:'), initialvalue=_('Доступ на кухню'), parent=a.window)
    if not name:
        return
    result = choose(a, a.project, 'lever_red', 0, 0)
    if not result:
        return
    profile, _ignored, _ignored = result
    spec = a.project['profiles'].get(profile)
    if not spec or spec['kind'] != 'object' or spec['counts'][0] < 2:
        messagebox.showerror(_('Два состояния'), _('Выберите объект с двумя кадрами в одном PNG.'), parent=a.window)
        return
    flag = 'sw_' + uuid.uuid4().hex[:10]
    a.project['switches'][flag] = name
    off = page(_('Выключен'), profile, 0, [dict(type='switch', flag=flag, operation='on')])
    on = page(_('Включён'), profile, 1, [dict(type='switch', flag=flag, operation='off')], dict(switch=flag, value=True))
    a.world.map['events'].append(dict(id='event_' + uuid.uuid4().hex[:10], name=name, x=x, y=y, pages=[off, on]))
    a.dirty = True
    a.reload_scene()
    a.invalidate()

def dialogue_choice(a, x, y):
    from editor.event_tools import occupied
    if occupied(a.world.map, x, y):
        messagebox.showinfo(_('Клетка занята'), _('Сначала удалите или измените существующее событие.'), parent=a.window)
        return
    result = [None]
    w = tk.Toplevel(a.window)
    w.title(_('Диалог с вариантами ответа'))
    footer = ttk.Frame(w, padding=8)
    footer.pack(side='bottom', fill='x')
    form = ttk.Frame(w, padding=10)
    form.pack(fill='both', expand=True)
    title = tk.StringVar(value=_('Диалог'))
    speaker = tk.StringVar(value='')
    cancel = tk.BooleanVar(value=False)
    ttk.Label(form, text=_('Название события')).grid(row=0, column=0, sticky='w', pady=4)
    ttk.Entry(form, textvariable=title, width=52).grid(row=0, column=1, pady=4)
    ttk.Label(form, text=_('Имя говорящего')).grid(row=1, column=0, sticky='w', pady=4)
    ttk.Entry(form, textvariable=speaker, width=52).grid(row=1, column=1, pady=4)
    ttk.Label(form, text=_('Вопрос или реплика')).grid(row=2, column=0, sticky='nw', pady=4)
    question = tk.Text(form, width=50, height=4, wrap='word')
    question.grid(row=2, column=1, pady=4)
    ttk.Label(form, text=_('Варианты, по одному в строке (2–10)')).grid(row=3, column=0, sticky='nw', pady=4)
    answers = tk.Text(form, width=50, height=8, wrap='word')
    answers.grid(row=3, column=1, pady=4)
    answers.insert('1.0', _('Да\nНет'))
    ttk.Checkbutton(form, text=_('Можно отменить (Escape)'), variable=cancel).grid(row=4, column=1, sticky='w', pady=4)
    ttk.Label(form, wraplength=480, justify='left', text=_('Событие будет без картинки. Графику и ответы на каждый вариант можно потом изменить двойным щелчком по событию.')).grid(row=5, column=1, sticky='w', pady=4)

    def save():
        labels = [line.strip() for line in answers.get('1.0', 'end-1c').split('\n') if line.strip()]
        if not 2 <= len(labels) <= 10:
            messagebox.showerror(_('Диалог'), _('Нужно от 2 до 10 вариантов, по одному в строке.'), parent=w)
            return
        if any((len(text) > 60 for text in labels)):
            messagebox.showerror(_('Диалог'), _('Название варианта должно быть не длиннее 60 символов.'), parent=w)
            return
        result[0] = (title.get().strip() or _('Диалог'), speaker.get().strip(), question.get('1.0', 'end-1c'), labels, cancel.get())
        w.destroy()
    ttk.Button(footer, text=_('Создать'), command=save).pack(side='left')
    ttk.Button(footer, text=_('Отмена'), command=w.destroy).pack(side='right')
    wait(a, w)
    if result[0] is None:
        return
    name, speaker_name, text, labels, can_cancel = result[0]
    options = [dict(label=text_label, commands=[dict(type='text', name=speaker_name, text=_('Ответ на «{0}»').format(text_label))]) for text_label in labels]
    command = dict(type='choice', name=speaker_name, text=text, options=options)
    if can_cancel:
        command['cancel'] = [dict(type='text', name=speaker_name, text=_('Разговор прерван.'))]
    event = dict(id='event_' + uuid.uuid4().hex[:10], name=name, x=x, y=y, pages=[page(_('Диалог'), 'none', 0, [command])])
    a.world.map['events'].append(event)
    a.selected = event['id']
    a.dirty = True
    a.invalidate()
