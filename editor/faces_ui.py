import hashlib
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, simpledialog, messagebox
from PIL import Image, ImageTk
from engine.faces import check, cell, uses
from editor.modal import wait
from editor.scroll_panel import fit_dialog
from support.i18n import _

def import_file(a, source):
    src = Path(source)
    Image.open(src).convert('RGBA')
    dest = a.root / 'assets' / 'imported' / ('face_' + hashlib.sha256(src.read_bytes()).hexdigest()[:12] + src.suffix.lower())
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() != dest.resolve():
        shutil.copyfile(src, dest)
    return str(dest.resolve())

def next_id(ids, prefix):
    n = 1
    while prefix + str(n) in ids:
        n += 1
    return prefix + str(n)

def unique(base, taken):
    name = base
    n = 2
    while name.lower() in {t.lower() for t in taken}:
        name = base + ' ' + str(n)
        n += 1
    return name

PREVIEW = 360


def show(a):
    p = a.project
    faces = p.setdefault('faces', {})
    w = tk.Toplevel(a.window)
    w.title(_('Аватарки и эмоции'))
    fit_dialog(w, 940, 720)
    state = dict(photo=None)
    state['blank'] = ImageTk.PhotoImage(Image.new('RGBA', (PREVIEW, PREVIEW), (60, 70, 90, 255)))
    face_ids = []
    emo_ids = []
    outer = ttk.Frame(w, padding=24)
    outer.pack(fill='both', expand=True)
    left = ttk.Frame(outer)
    left.pack(side='left', fill='y', padx=(0, 20))
    mid = ttk.Frame(outer)
    mid.pack(side='left', fill='y', padx=(0, 20))
    right = ttk.Frame(outer)
    right.pack(side='left', fill='both', expand=True)
    ttk.Label(left, text=_('Аватарки (персонажи)')).pack(anchor='w')
    face_list = tk.Listbox(left, width=26, height=22, exportselection=False)
    face_list.pack(fill='y', expand=True)
    ttk.Label(mid, text=_('Эмоции аватарки')).pack(anchor='w')
    emo_list = tk.Listbox(mid, width=26, height=22, exportselection=False)
    emo_list.pack(fill='both', expand=True)
    ttk.Label(right, text=_('Предпросмотр')).pack(anchor='w')
    preview = tk.Label(right, image=state['blank'], text=_('Нет изображения'), compound='center')
    preview.pack(anchor='nw')

    def changed():
        check(faces)
        a.dirty = True
        a.invalidate()

    def selected_face():
        sel = face_list.curselection()
        return face_ids[sel[0]] if sel else None

    def selected_emotion():
        sel = emo_list.curselection()
        return emo_ids[sel[0]] if sel else None

    def emotion_of(fid, eid):
        return next((e for e in faces[fid]['emotions'] if e['id'] == eid), None)

    def show_preview(*_ignored):
        preview.configure(image=state['blank'], text=_('Нет изображения'), compound='center')
        fid = selected_face()
        eid = selected_emotion()
        if not fid or not eid:
            return
        e = emotion_of(fid, eid)
        try:
            im = cell(e['file'], e.get('cols', 1), e.get('rows', 1), e.get('index', 0))
            ratio = min(PREVIEW / im.width, PREVIEW / im.height)
            im = im.resize((max(1, round(im.width * ratio)), max(1, round(im.height * ratio))), Image.Resampling.LANCZOS)
            bg = Image.new('RGBA', (PREVIEW, PREVIEW), (60, 70, 90, 255))
            bg.alpha_composite(im, ((PREVIEW - im.width) // 2, (PREVIEW - im.height) // 2))
            state['photo'] = ImageTk.PhotoImage(bg)
            preview.configure(image=state['photo'], text='')
        except Exception as exc:
            preview.configure(image=state['blank'], text=_('Не открывается: {0}').format(str(exc)), wraplength=PREVIEW - 20, compound='center')

    def refresh_emotions(select=None):
        emo_list.delete(0, 'end')
        emo_ids[:] = []
        fid = selected_face()
        if fid:
            for e in faces[fid]['emotions']:
                emo_ids.append(e['id'])
                emo_list.insert('end', e['name'])
        if select in emo_ids:
            emo_list.selection_set(emo_ids.index(select))
        show_preview()

    def refresh_faces(select=None):
        face_list.delete(0, 'end')
        face_ids[:] = list(faces)
        for fid in face_ids:
            face_list.insert('end', faces[fid]['name'] + '  (' + str(len(faces[fid]['emotions'])) + ')')
        if select in face_ids:
            face_list.selection_set(face_ids.index(select))
        refresh_emotions()
    face_list.bind('<<ListboxSelect>>', lambda e: refresh_emotions())
    emo_list.bind('<<ListboxSelect>>', show_preview)

    def add_face():
        name = simpledialog.askstring(_('Аватарка'), _('Имя персонажа:'), parent=w)
        if not name or not name.strip():
            return
        if name.strip().lower() in {f['name'].lower() for f in faces.values()}:
            messagebox.showinfo(_('Аватарка'), _('Такая аватарка уже есть.'), parent=w)
            return
        fid = next_id(faces, 'f')
        faces[fid] = dict(name=name.strip(), emotions=[])
        changed()
        refresh_faces(fid)

    def rename_face():
        fid = selected_face()
        if not fid:
            return
        name = simpledialog.askstring(_('Аватарка'), _('Новое имя:'), initialvalue=faces[fid]['name'], parent=w)
        if not name or not name.strip():
            return
        if name.strip().lower() in {f['name'].lower() for k, f in faces.items() if k != fid}:
            messagebox.showinfo(_('Аватарка'), _('Такая аватарка уже есть.'), parent=w)
            return
        faces[fid]['name'] = name.strip()
        changed()
        refresh_faces(fid)

    def delete_face():
        fid = selected_face()
        if not fid:
            return
        if any((used[0] == fid for used in uses(p))):
            messagebox.showerror(_('Аватарка'), _('Эта аватарка используется в командах. Сначала уберите её из реплик.'), parent=w)
            return
        if messagebox.askyesno(_('Аватарка'), _('Удалить аватарку «{0}» со всеми эмоциями?').format(faces[fid]['name']), parent=w):
            del faces[fid]
            changed()
            refresh_faces()

    def edit_emotion(fid, old=None):
        result = [None]
        d = tk.Toplevel(w)
        d.title(_('Эмоция'))
        box = ttk.Frame(d, padding=16)
        box.pack(fill='both', expand=True)
        old = old or {}
        vals = dict(name=tk.StringVar(value=old.get('name', '')), file=tk.StringVar(value=old.get('file', '')), cols=tk.StringVar(value=str(old.get('cols', 1))), rows=tk.StringVar(value=str(old.get('rows', 1))), index=tk.StringVar(value=str(old.get('index', 0) + 1)))
        labels = [('name', _('Название эмоции')), ('file', _('Файл картинки')), ('cols', _('Столбцов в листе')), ('rows', _('Строк в листе')), ('index', _('Номер лица (с 1)'))]
        for i, (key, text) in enumerate(labels):
            ttk.Label(box, text=text).grid(row=i, column=0, sticky='w', padx=8, pady=5)
            ttk.Entry(box, textvariable=vals[key], width=44 if key == 'file' else 14).grid(row=i, column=1, sticky='w', pady=5)

        def choose():
            name = filedialog.askopenfilename(parent=d, filetypes=[(_('Картинка'), '*.png *.jpg *.jpeg *.webp *.gif')])
            if name:
                vals['file'].set(name)
        ttk.Button(box, text=_('Выбрать…'), command=choose).grid(row=1, column=2, padx=6)
        ttk.Label(box, text=_('Одиночная картинка: 1 столбец, 1 строка, номер 1. Лист: любое число столбцов и строк, номера идут слева направо и сверху вниз.'), wraplength=420).grid(row=5, column=0, columnspan=3, padx=8, pady=6)

        def ok():
            try:
                name = vals['name'].get().strip()
                if not name:
                    raise ValueError(_('Введите название эмоции'))
                taken = [e['name'] for e in faces[fid]['emotions'] if e['id'] != old.get('id')]
                if name.lower() in {t.lower() for t in taken}:
                    raise ValueError(_('Такая эмоция уже есть у этой аватарки'))
                if not vals['file'].get().strip():
                    raise ValueError(_('Выберите файл'))
                cols = int(vals['cols'].get())
                rows = int(vals['rows'].get())
                index = int(vals['index'].get()) - 1
                if not (1 <= cols <= 64 and 1 <= rows <= 64) or not 0 <= index < cols * rows:
                    raise ValueError(_('Проверьте столбцы, строки и номер лица'))
                result[0] = dict(name=name, file=import_file(a, vals['file'].get().strip()), cols=cols, rows=rows, index=index)
                d.destroy()
            except Exception as exc:
                messagebox.showerror(_('Эмоция'), str(exc), parent=d)
        ttk.Button(box, text=_('ОК'), command=ok).grid(row=6, column=0, padx=8, pady=8)
        ttk.Button(box, text=_('Отмена'), command=d.destroy).grid(row=6, column=1, pady=8, sticky='w')
        wait(a, d)
        return result[0]

    def add_emotion():
        fid = selected_face()
        if not fid:
            messagebox.showinfo(_('Эмоция'), _('Сначала выберите или создайте аватарку.'), parent=w)
            return
        data = edit_emotion(fid)
        if data:
            data['id'] = next_id([e['id'] for e in faces[fid]['emotions']], 'e')
            faces[fid]['emotions'].append(data)
            changed()
            refresh_faces(fid)
            refresh_emotions(data['id'])

    def add_sheet():
        fid = selected_face()
        if not fid:
            messagebox.showinfo(_('Эмоция'), _('Сначала выберите или создайте аватарку.'), parent=w)
            return
        source = filedialog.askopenfilename(parent=w, filetypes=[(_('Лист лиц'), '*.png *.jpg *.jpeg *.webp')])
        if not source:
            return
        cols = simpledialog.askinteger(_('Лист'), _('Столбцов:'), initialvalue=4, minvalue=1, maxvalue=64, parent=w)
        rows = simpledialog.askinteger(_('Лист'), _('Строк:'), initialvalue=2, minvalue=1, maxvalue=64, parent=w)
        base = simpledialog.askstring(_('Лист'), _('Название эмоций (будет «Название 1», «Название 2» …):'), initialvalue=_('Эмоция'), parent=w)
        if not cols or not rows or not base:
            return
        file = import_file(a, source)
        taken = [e['name'] for e in faces[fid]['emotions']]
        ids = [e['id'] for e in faces[fid]['emotions']]
        for i in range(cols * rows):
            name = unique(base.strip() + ' ' + str(i + 1), taken)
            taken.append(name)
            eid = next_id(ids, 'e')
            ids.append(eid)
            faces[fid]['emotions'].append(dict(id=eid, name=name, file=file, cols=cols, rows=rows, index=i))
        changed()
        refresh_faces(fid)

    def change_emotion():
        fid = selected_face()
        eid = selected_emotion()
        if not fid or not eid:
            return
        old = emotion_of(fid, eid)
        data = edit_emotion(fid, old)
        if data:
            old.update(data)
            changed()
            refresh_faces(fid)
            refresh_emotions(eid)

    def move_emotion(delta):
        fid = selected_face()
        eid = selected_emotion()
        if not fid or not eid:
            return
        items = faces[fid]['emotions']
        i = emo_ids.index(eid)
        j = i + delta
        if 0 <= j < len(items):
            items[i], items[j] = (items[j], items[i])
            changed()
            refresh_emotions(eid)

    def delete_emotion():
        fid = selected_face()
        eid = selected_emotion()
        if not fid or not eid:
            return
        if (fid, eid) in uses(p):
            messagebox.showerror(_('Эмоция'), _('Эта эмоция используется в командах. Сначала замените её в репликах.'), parent=w)
            return
        faces[fid]['emotions'] = [e for e in faces[fid]['emotions'] if e['id'] != eid]
        changed()
        refresh_faces(fid)
    for text, command in [(_('Добавить'), add_face), (_('Переименовать'), rename_face), (_('Удалить'), delete_face)]:
        ttk.Button(left, text=text, command=command).pack(fill='x', pady=2)
    row = ttk.Frame(mid)
    row.pack(fill='x')
    for column in range(2):
        row.columnconfigure(column, weight=1, uniform='emotions')
    for number, (text, command) in enumerate([(_('Добавить…'), add_emotion), (_('Из листа…'), add_sheet), (_('Изменить…'), change_emotion), (_('Удалить'), delete_emotion), (_('↑ Выше'), lambda: move_emotion(-1)), (_('↓ Ниже'), lambda: move_emotion(1))]):
        ttk.Button(row, text=text, command=command).grid(row=number // 2, column=number % 2, sticky='ew', padx=(0, 2) if number % 2 == 0 else (2, 0), pady=2)
    ttk.Button(right, text=_('Закрыть'), command=w.destroy).pack(side='bottom', anchor='e', pady=2, ipadx=14)
    refresh_faces()
    wait(a, w)
