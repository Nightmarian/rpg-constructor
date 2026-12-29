import copy
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, colorchooser
from PIL import Image, ImageTk
from engine.text import pages as make_pages
from editor.modal import wait
from editor.scroll_panel import ScrollPanel, fit_dialog
from editor.conditions import Condition, options, get_key, label, var_options, var_label, item_options, item_label
from engine.dialogue_style import check as check_style

MAX_CHOICES = 10
FIT_NAMES = {'auto': 'Авто (по пропорциям экрана)', 'fit': 'Вписать целиком', 'cover': 'Заполнить экран (края обрежутся)', 'stretch': 'Растянуть на весь экран'}
POS_NAMES = {'bottom': 'Снизу', 'center': 'По центру', 'top': 'Сверху'}
SIDE_NAMES = {'left': 'Слева', 'right': 'Справа'}
PRESET_LABELS = {'': 'Как у спрайта', 'gray': 'Чёрно-белый', 'sepia': 'Сепия', 'dark': 'Тёмный', 'red': 'Красноватый (гнев)', 'blue': 'Синеватый (холод)', 'ghost': 'Полупрозрачный (призрак)'}
POSE_MAIN = '(основной спрайт)'
ALL_PORTRAITS = 'Все портреты'
NO_SPEAKER = 'Никто (без подсветки)'
LEGACY_TYPES = ('show_portrait', 'hide_portrait')
WINDOW_FIELDS = (('opacity', 'Прозрачность фона, %', 0, 100), ('height', 'Высота окна', 60, 400), ('margin', 'Отступ от краёв (ширина окна)', 0, 120))
CAST_MODES = {'keep': 'Не менять (оставить как было)', 'set': 'Задать состав', 'clear': 'Убрать всех'}
from engine.portraits import DIM_DEFAULT, resolve as resolve_portrait


def cast_var_rows(p, members):
    chars = p.get('portraits', {})
    rows = []
    for m in members:
        char = chars.get(m.get('char'))
        if char is None:
            continue
        pose = next((s['name'] for s in char['poses'] if s['id'] == m.get('pose')), POSE_MAIN)
        rows.append(dict(char=tk.StringVar(value=char['name']), pose=tk.StringVar(value=pose), preset=tk.StringVar(value=PRESET_LABELS.get(m.get('preset') or '', PRESET_LABELS['']))))
    return rows


def cast_members(p, rows):
    chars = p.get('portraits', {})
    result = []
    seen = set()
    for r in rows:
        cid = next((k for k, ch in chars.items() if ch['name'] == r['char'].get()), None)
        if cid is None:
            raise ValueError('Выберите персонажа в каждой строке состава или удалите пустую строку')
        if cid in seen:
            raise ValueError('Персонаж «' + chars[cid]['name'] + '» указан в составе дважды')
        seen.add(cid)
        member = dict(char=cid)
        pose = next((s['id'] for s in chars[cid]['poses'] if s['name'] == r['pose'].get()), None)
        if pose:
            member['pose'] = pose
        preset = next((k for k, label in PRESET_LABELS.items() if label == r['preset'].get()), '')
        if preset:
            member['preset'] = preset
        result.append(member)
    return result
TYPES = {'Общий переключатель': 'switch', 'Локальный переключатель': 'self_switch', 'Переменная (число)': 'variable', 'Дать предмет': 'give_item', 'Забрать предмет': 'take_item', 'Показать текст': 'text', 'Выбор (варианты ответа)': 'choice', 'Если / Иначе': 'if', 'Блок «Одновременно»': 'parallel', 'Перейти на локацию': 'transfer', 'Ожидание': 'wait', 'Проиграть звук': 'sound', 'Показать картинку': 'show_image', 'Показать видео': 'show_video', 'Скрыть картинку': 'hide_image', 'Скрыть героя': 'hide_hero', 'Показать героя': 'show_hero', 'Затемнить экран': 'fade_out', 'Осветлить экран / вспышка': 'fade_in', 'Сохранить игру': 'save_game', 'Одновременно (И)': 'and', 'Интерактивная картинка': 'interactive', 'Показать портрет': 'show_portrait', 'Убрать портрет': 'hide_portrait', 'Комментарий': 'comment', 'Разделитель': 'separator'}

def edit(a, p, old=None):
    c = copy.deepcopy(old) if old else dict(type=next(iter(TYPES.values())))
    result = [None]
    w = tk.Toplevel(a.window)
    w.withdraw()
    w.title('Команда')
    fit_dialog(w, 620, 280)
    footer = ttk.Frame(w, padding=8)
    footer.pack(side='bottom', fill='x')
    kind = tk.StringVar(value=next((k for k, v in TYPES.items() if v == c['type'])))
    combo = ttk.Combobox(w, textvariable=kind, values=[k for k, v in TYPES.items() if v not in LEGACY_TYPES or v == c['type']], state='readonly', width=40)
    combo.pack(padx=10, pady=8)
    scroll = ScrollPanel(w)
    scroll.pack(side='left', fill='both', expand=True)
    body = scroll.content
    preview_frame = ttk.Frame(w, padding=8)
    ttk.Label(preview_frame, text='Так будет выглядеть окно').pack(anchor='w')
    preview_label = tk.Label(preview_frame)
    preview_label.pack()
    insert_var = tk.StringVar()
    ttk.Label(preview_frame, text='Вставить значение переменной в текст:').pack(anchor='w', pady=(12, 2))
    insert_box = ttk.Combobox(preview_frame, textvariable=insert_var, values=var_options(p)[1:], state='readonly', width=40)
    insert_box.pack(anchor='w')

    def insert_variable():
        key = get_key(insert_var.get())
        if key and extra[0] is not None:
            extra[0].insert('insert', '{' + key + '}')
            extra[0].focus_set()
            refresh_preview()
    ttk.Button(preview_frame, text='Вставить в текст', command=insert_variable).pack(anchor='w', pady=4)
    ttk.Label(preview_frame, text='В игре {var_001} заменится текущим числом.', wraplength=420).pack(anchor='w')
    traced = set()
    values = {}
    extra = [None]
    cast_state = dict(mode='keep' if c.get('cast') is None else ('set' if c['cast'] else 'clear'), rows=cast_var_rows(p, c.get('cast') or []))
    rows = [dict(var=tk.StringVar(value=o.get('label', '')), commands=copy.deepcopy(o.get('commands', []))) for o in c.get('options', [])]
    if not rows:
        rows = [dict(var=tk.StringVar(value='Да'), commands=[]), dict(var=tk.StringVar(value='Нет'), commands=[])]
    else_on = tk.BooleanVar(value=bool(c.get('has_else', bool(c.get('else')))))
    cancel = dict(on=tk.BooleanVar(value=c.get('cancel') is not None), commands=copy.deepcopy(c.get('cancel') or []))

    def field(row, key, text, value, choices=None):
        ttk.Label(body, text=text).grid(row=row, column=0, sticky='w', pady=6)
        var = tk.StringVar(value=str(value))
        values[key] = var
        widget = ttk.Combobox(body, textvariable=var, values=choices, state='readonly', width=44) if choices is not None else ttk.Entry(body, textvariable=var, width=44)
        widget.grid(row=row, column=1, pady=6, sticky='w')
        return widget

    def face_fields(row):
        faces = p.get('faces', {})
        ref = c.get('face') or {}
        current = faces.get(ref.get('id'))
        face_widget = field(row, 'face_id', 'Аватарка', current['name'] if current else 'Нет', ['Нет'] + [f['name'] for f in faces.values()])
        names = [e['name'] for e in current['emotions']] if current else []
        chosen = next((e['name'] for e in (current or {}).get('emotions', []) if e['id'] == ref.get('emotion')), names[0] if names else '')
        emotion_widget = field(row + 1, 'face_emotion', 'Эмоция', chosen, names)
        ttk.Label(body, text='Аватарки и эмоции создаются в меню Ресурсы → Аватарки и эмоции…').grid(row=row + 2, column=0, columnspan=3, sticky='w')

        def update(*_):
            face = next((f for f in p.get('faces', {}).values() if f['name'] == values['face_id'].get()), None)
            listing = [e['name'] for e in face['emotions']] if face else []
            emotion_widget['values'] = listing
            values['face_emotion'].set(listing[0] if listing else '')
        values['face_id'].trace_add('write', update)

        def edit_faces():
            from editor.faces_ui import show as show_faces
            before = next((k for k, f in p.get('faces', {}).items() if f['name'] == values['face_id'].get()), None)
            keep = values['face_emotion'].get()
            show_faces(a)
            fresh = p.get('faces', {})
            face_widget['values'] = ['Нет'] + [f['name'] for f in fresh.values()]
            values['face_id'].set(fresh[before]['name'] if before in fresh else 'Нет')
            update()
            if keep in list(emotion_widget['values']):
                values['face_emotion'].set(keep)
        ttk.Button(body, text='Редактировать…', command=edit_faces).grid(row=row, column=2, padx=4)

    def read_face():
        faces = p.get('faces', {})
        name = values['face_id'].get()
        fid, face = next(((k, f) for k, f in faces.items() if f['name'] == name), (None, None))
        if face is None:
            return None
        eid = next((e['id'] for e in face['emotions'] if e['name'] == values['face_emotion'].get()), None)
        if eid is None:
            raise ValueError('Выберите эмоцию аватарки (добавьте её в Ресурсы → Аватарки и эмоции…)')
        return dict(id=fid, emotion=eid)

    def style_fields(row):
        s = c.get('style', {})
        ttk.Label(body, text='Окно этой реплики (пусто — как в настройках проекта)').grid(row=row, column=0, columnspan=3, sticky='w', pady=(12, 2))
        field(row + 1, 'st_position', 'Положение окна', POS_NAMES.get(s.get('position'), 'Как в проекте'), ['Как в проекте'] + list(POS_NAMES.values()))
        field(row + 2, 'st_face_side', 'Сторона аватарки', SIDE_NAMES.get(s.get('face_side'), 'Как в проекте'), ['Как в проекте'] + list(SIDE_NAMES.values()))
        field(row + 3, 'st_text_color', 'Цвет текста, #rrggbb', s.get('text_color', ''))
        field(row + 4, 'st_name_color', 'Цвет имени, #rrggbb', s.get('name_color', ''))
        field(row + 5, 'st_speed', 'Печать, символов/с', s.get('speed', ''))
        for shift_row, color_key in ((3, 'st_text_color'), (4, 'st_name_color')):
            def choose_color(var=values[color_key]):
                current = var.get().strip()
                start = current if len(current) == 7 and current.startswith('#') else None
                chosen = colorchooser.askcolor(color=start, parent=w)
                if chosen and chosen[1]:
                    var.set(chosen[1])
            ttk.Button(body, text='Выбрать…', command=choose_color).grid(row=row + shift_row, column=2, padx=4)

    def read_style():
        style = {}
        position = {name: key for key, name in POS_NAMES.items()}.get(values['st_position'].get())
        if position:
            style['position'] = position
        side = {name: key for key, name in SIDE_NAMES.items()}.get(values['st_face_side'].get())
        if side:
            style['face_side'] = side
        for key in ('text_color', 'name_color'):
            text = values['st_' + key].get().strip()
            if text:
                style[key] = text
        speed = values['st_speed'].get().strip()
        if speed:
            style['speed'] = int(speed)
        check_style(style, True)
        return style

    def file_field(row, key, text, value, patterns):
        ttk.Label(body, text=text).grid(row=row, column=0, sticky='w', pady=6)
        var = tk.StringVar(value=str(value))
        values[key] = var
        ttk.Entry(body, textvariable=var, width=44).grid(row=row, column=1, pady=6, sticky='w')
        def choose():
            name = filedialog.askopenfilename(parent=w, filetypes=patterns)
            if name:
                var.set(name)
        ttk.Button(body, text='Выбрать…', command=choose).grid(row=row, column=2, padx=4)

    def draw_rows(holder, controls):
        for child in holder.winfo_children():
            child.destroy()
        for child in controls.winfo_children():
            child.destroy()
        for i, row in enumerate(rows):
            ttk.Entry(holder, textvariable=row['var'], width=44).grid(row=i, column=1, pady=3)
            ttk.Button(holder, text='↑', width=3, command=lambda i=i: shift(i, -1, holder, controls)).grid(row=i, column=2, padx=2)
            ttk.Button(holder, text='↓', width=3, command=lambda i=i: shift(i, 1, holder, controls)).grid(row=i, column=3, padx=2)
            ttk.Button(holder, text='✕', width=3, command=lambda i=i: remove(i, holder, controls)).grid(row=i, column=4, padx=2)
        add = ttk.Button(controls, text='Добавить вариант', command=lambda: add_row(holder, controls))
        add.pack(side='left')
        ttk.Label(controls, text='  (от 2 до ' + str(MAX_CHOICES) + ')').pack(side='left')
        if len(rows) >= MAX_CHOICES:
            add.state(['disabled'])
        for row in rows:
            if id(row['var']) not in traced:
                traced.add(id(row['var']))
                row['var'].trace_add('write', refresh_preview)
        refresh_preview()

    def shift(i, delta, holder, controls):
        j = i + delta
        if 0 <= j < len(rows):
            rows[i], rows[j] = (rows[j], rows[i])
            draw_rows(holder, controls)

    def remove(i, holder, controls):
        if len(rows) <= 2:
            messagebox.showinfo('Выбор', 'Нужно минимум два варианта.', parent=w)
            return
        if rows[i]['commands'] and (not messagebox.askyesno('Выбор', 'У этого варианта есть команды. Удалить вариант вместе с ними?', parent=w)):
            return
        rows.pop(i)
        draw_rows(holder, controls)

    def add_row(holder, controls):
        if len(rows) < MAX_CHOICES:
            rows.append(dict(var=tk.StringVar(value=''), commands=[]))
            draw_rows(holder, controls)

    def pick_point():
        from editor.point_picker import pick
        try:
            current = (int(values['tx'].get()), int(values['ty'].get()))
        except ValueError:
            current = None
        got = pick(a, p, values['target'].get(), current)
        if got:
            values['tx'].set(got[0])
            values['ty'].set(got[1])

    def refresh_preview(*_):
        try:
            kind_now = TYPES[kind.get()]
            if kind_now not in ('text', 'choice') or extra[0] is None:
                return
            style = dict(read_style() or {})
            try:
                style.update(read_window())
            except ValueError:
                pass
            face = read_face()
            listing = make_pages(a.root, p, values['name'].get(), extra[0].get('1.0', 'end-1c'), style or None, face)
            image = Image.new('RGB', (480, 270), (52, 70, 92))
            if listing:
                choice = dict(labels=[r['var'].get() or '...' for r in rows], index=0) if kind_now == 'choice' else None
                if kind_now == 'text':
                    cast, speaker = preview_cast()
                    if cast:
                        for pic, left, top, _pw, _ph in a.scene.portrait_ops(cast, speaker, image.size, p.get('portrait_dim') or DIM_DEFAULT):
                            image.paste(pic, (left, top), pic)
                a.scene.dialogue(image, p, listing[0], choice)
            photo = ImageTk.PhotoImage(image)
            preview_label.configure(image=photo)
            preview_label.image = photo
        except Exception:
            pass

    def resize_for(t):
        w.update_idletasks()
        side = preview_frame.winfo_reqwidth() if t in ('text', 'choice') else 0
        width = min(max(520, body.winfo_reqwidth() + side + 50), max(400, w.winfo_screenwidth() - 100))
        height = min(max(260, max(body.winfo_reqheight(), preview_frame.winfo_reqheight() if t in ('text', 'choice') else 0) + combo.winfo_reqheight() + footer.winfo_reqheight() + 75), max(260, w.winfo_screenheight() - 160))
        w.minsize(min(520, width), min(260, height))
        w.geometry(f'{width}x{height}')

    def preview_cast():
        if cast_state['mode'] != 'set':
            return [], None
        try:
            members = cast_members(p, cast_state['rows'])
        except ValueError:
            return [], None
        items = []
        for m in members:
            src = resolve_portrait(p, dict(id=m['char'], pose=m.get('pose')), m.get('preset'))
            if src is not None:
                items.append(dict(char=m['char'], src=src))
        speaker = next((k for k, ch in p.get('portraits', {}).items() if 'speaker' in values and ch['name'] == values['speaker'].get()), None)
        return items, speaker

    cast_ui = dict(box=None)

    def read_window():
        result = {}
        for key, label, low, high in WINDOW_FIELDS:
            var = values.get('st_' + key)
            raw = var.get().strip() if var is not None else ''
            if not raw:
                continue
            try:
                number = int(raw)
            except ValueError:
                raise ValueError(label + ': нужно целое число')
            if not low <= number <= high:
                raise ValueError(label + ': от ' + str(low) + ' до ' + str(high))
            result[key] = number
        return result

    def open_library():
        from editor.portraits_ui import show as show_library
        from editor.modal import wait
        wait(a, show_library(a))
        side_blocks(True)

    def side_blocks(trace=False):
        chars = p.get('portraits', {})
        names = [ch['name'] for ch in chars.values()]
        kept = {k: values[k].get() for k in ('speaker', 'st_opacity', 'st_height', 'st_margin') if k in values}
        if cast_ui['box'] is not None:
            cast_ui['box'].destroy()
        cast_state['rows'] = [r for r in cast_state['rows'] if r['char'].get() in names]
        box = ttk.Frame(preview_frame)
        cast_ui['box'] = box
        box.pack(anchor='w', fill='x', pady=(10, 0))
        fresh = []
        window = ttk.LabelFrame(box, text='Окно этой реплики (пусто — как в проекте)', padding=6)
        window.pack(fill='x')
        override = c.get('style') or {}
        for i, (key, label, low, high) in enumerate(WINDOW_FIELDS):
            ttk.Label(window, text=label + ' (' + str(low) + '–' + str(high) + ')').grid(row=i, column=0, sticky='w', pady=2)
            var = tk.StringVar(value=kept.get('st_' + key, str(override.get(key, ''))))
            values['st_' + key] = var
            fresh.append(var)
            ttk.Entry(window, textvariable=var, width=7).grid(row=i, column=1, padx=6, pady=2)
        cast = ttk.LabelFrame(box, text='Кто на сцене (крупные спрайты)', padding=6)
        cast.pack(fill='x', pady=(8, 0))
        if not chars:
            ttk.Label(cast, text='Персонажей пока нет.').pack(anchor='w')
            ttk.Button(cast, text='Крупные спрайты…', command=open_library).pack(anchor='w', pady=4)
        else:
            mode_var = tk.StringVar(value=CAST_MODES[cast_state['mode']])
            values['cast_mode'] = mode_var
            fresh.append(mode_var)
            ttk.Combobox(cast, textvariable=mode_var, values=list(CAST_MODES.values()), state='readonly', width=30).grid(row=0, column=0, columnspan=2, sticky='w')
            holder = ttk.Frame(cast)
            holder.grid(row=1, column=0, columnspan=2, sticky='w', pady=4)
            buttons = ttk.Frame(cast)
            buttons.grid(row=2, column=0, columnspan=2, sticky='w')
            library_button = ttk.Button(buttons, text='Крупные спрайты…', command=open_library)
            library_button.pack(side='left')
            adder = ttk.Button(buttons, text='Добавить участника')
            adder.pack(side='left', padx=(0, 6), before=library_button)
            ttk.Label(cast, text='Говорит').grid(row=3, column=0, sticky='w', pady=(6, 0))
            chosen = kept.get('speaker')
            if chosen not in names + [NO_SPEAKER]:
                chosen = next((ch['name'] for k, ch in chars.items() if k == c.get('speaker')), NO_SPEAKER)
            speaker_var = tk.StringVar(value=chosen)
            values['speaker'] = speaker_var
            fresh.append(speaker_var)
            ttk.Combobox(cast, textvariable=speaker_var, values=[NO_SPEAKER] + names, state='readonly', width=24).grid(row=3, column=1, sticky='w', pady=(6, 0))

            def poses_of(name):
                ch = next((x for x in chars.values() if x['name'] == name), None)
                return [POSE_MAIN] + ([s['name'] for s in ch['poses']] if ch else [])

            def changed_row(r, pose_box):
                pose_box.configure(values=poses_of(r['char'].get()))
                r['pose'].set(POSE_MAIN)
                refresh_preview()

            def remove(i):
                del cast_state['rows'][i]
                draw()
                refresh_preview()

            def draw():
                for child in holder.winfo_children():
                    child.destroy()
                for i, r in enumerate(cast_state['rows']):
                    char_box = ttk.Combobox(holder, textvariable=r['char'], values=names, state='readonly', width=14)
                    char_box.grid(row=i, column=0, padx=2, pady=2)
                    pose_box = ttk.Combobox(holder, textvariable=r['pose'], values=poses_of(r['char'].get()), state='readonly', width=16)
                    pose_box.grid(row=i, column=1, padx=2, pady=2)
                    preset_box = ttk.Combobox(holder, textvariable=r['preset'], values=list(PRESET_LABELS.values()), state='readonly', width=18)
                    preset_box.grid(row=i, column=2, padx=2, pady=2)
                    ttk.Button(holder, text='✕', width=3, command=lambda i=i: remove(i)).grid(row=i, column=3, padx=2)
                    char_box.bind('<<ComboboxSelected>>', lambda e, r=r, box=pose_box: changed_row(r, box))
                    pose_box.bind('<<ComboboxSelected>>', lambda e: refresh_preview())
                    preset_box.bind('<<ComboboxSelected>>', lambda e: refresh_preview())
                if cast_state['mode'] == 'set':
                    holder.grid()
                else:
                    holder.grid_remove()

            def new_row():
                taken = {r['char'].get() for r in cast_state['rows']}
                free = next((n for n in names if n not in taken), names[0])
                cast_state['rows'].append(dict(char=tk.StringVar(value=free), pose=tk.StringVar(value=POSE_MAIN), preset=tk.StringVar(value=PRESET_LABELS[''])))

            def add_member():
                before = len(cast_state['rows'])
                if cast_state['mode'] != 'set':
                    mode_var.set(CAST_MODES['set'])
                if len(cast_state['rows']) == before:
                    new_row()
                    draw()
                    resize_for('text')
                    refresh_preview()

            def mode_changed(*_):
                cast_state['mode'] = next(k for k, label in CAST_MODES.items() if label == mode_var.get())
                if cast_state['mode'] == 'set' and not cast_state['rows']:
                    new_row()
                draw()
                resize_for('text')
                refresh_preview()
            adder.configure(command=add_member)
            mode_var.trace_add('write', mode_changed)
            draw()
        if trace:
            for var in fresh:
                var.trace_add('write', refresh_preview)
            resize_for('text')
            refresh_preview()

    scene_state = dict(layers=copy.deepcopy(c.get('layers', [])))

    def open_layers():
        from editor.hotspots_ui import edit_layers
        got = edit_layers(a, p, values['file'].get().strip(), scene_state['layers'], w)
        if got is not None:
            scene_state['layers'] = got


    def toggle_else():
        if not else_on.get() and c.get('else'):
            if not messagebox.askyesno('Команда', 'В ветке «ИНАЧЕ» есть команды. Убрать ветку вместе с ними?', parent=w):
                else_on.set(True)

    def rebuild(*_):
        for child in body.winfo_children():
            child.destroy()
        values.clear()
        if cast_ui['box'] is not None:
            cast_ui['box'].destroy()
            cast_ui['box'] = None
        extra[0] = None
        scroll.canvas.yview_moveto(0)
        t = TYPES[kind.get()]
        if t in ('text', 'comment'):
            if t == 'text':
                field(0, 'name', 'Имя', c.get('name', ''))
            ttk.Label(body, text='Текст' if t == 'text' else 'Заметка').grid(row=1, column=0, sticky='nw', pady=6, padx=(0, 8))
            text = tk.Text(body, width=56, height=14, wrap='word', font=('Segoe UI', 11))
            text.grid(row=1, column=1, columnspan=2, pady=6, sticky='w')
            text.insert('1.0', c.get('text', ''))
            extra[0] = text
            if t == 'text':
                face_fields(2)
                style_fields(5)
                side_blocks()
            else:
                ttk.Label(body, text='Заметка для автора: в игре не показывается и ничего не делает. Нужна, чтобы подписать кусок события (например, «Здесь начинается квест»).', wraplength=520, justify='left').grid(row=2, column=0, columnspan=3, sticky='w', pady=6)
        elif t == 'show_portrait':
            chars = p.get('portraits', {})
            names = [ch['name'] for ch in chars.values()]
            ref = c.get('portrait') or {}
            current = chars.get(ref.get('id'))
            first = current['name'] if current else (names[0] if names else '')

            def pose_names(name):
                ch = next((x for x in chars.values() if x['name'] == name), None)
                return [POSE_MAIN] + ([s['name'] for s in ch['poses']] if ch else [])
            field(0, 'pchar', 'Персонаж', first, names)
            chosen = next((s['name'] for s in (current or {}).get('poses', []) if s['id'] == ref.get('pose')), POSE_MAIN)
            pose_widget = field(1, 'ppose', 'Спрайт', chosen, pose_names(first))
            field(2, 'ppreset', 'Фильтр на время показа', PRESET_LABELS.get(c.get('preset') or '', PRESET_LABELS['']), list(PRESET_LABELS.values()))
            ttk.Label(body, text='Персонажи и спрайты создаются в меню Ресурсы → Крупные спрайты…  Повторная команда для того же персонажа меняет его спрайт. Если спрайт не выбран, показывается основной.', wraplength=520, justify='left').grid(row=3, column=0, columnspan=3, sticky='w', pady=6)

            def update_poses(*_):
                pose_widget['values'] = pose_names(values['pchar'].get())
                values['ppose'].set(POSE_MAIN)
            values['pchar'].trace_add('write', update_poses)
        elif t == 'hide_portrait':
            chars = p.get('portraits', {})
            current = chars.get(c.get('char'))
            field(0, 'pchar', 'Кого убрать', current['name'] if current else ALL_PORTRAITS, [ALL_PORTRAITS] + [ch['name'] for ch in chars.values()])
        elif t == 'choice':
            field(0, 'name', 'Имя', c.get('name', ''))
            ttk.Label(body, text='Вопрос или реплика').grid(row=1, column=0, sticky='nw', pady=6, padx=(0, 8))
            text = tk.Text(body, width=56, height=7, wrap='word', font=('Segoe UI', 11))
            text.grid(row=1, column=1, columnspan=2, pady=6, sticky='w')
            text.insert('1.0', c.get('text', ''))
            extra[0] = text
            ttk.Label(body, text='Варианты ответа').grid(row=3, column=0, sticky='nw', pady=6, padx=(0, 8))
            holder = ttk.Frame(body)
            holder.grid(row=3, column=1, sticky='w', pady=2)
            controls = ttk.Frame(body)
            controls.grid(row=4, column=1, sticky='w', pady=6)
            draw_rows(holder, controls)
            ttk.Checkbutton(body, text='Можно отменить (Escape)', variable=cancel['on']).grid(row=5, column=0, columnspan=3, sticky='w', pady=4)
            ttk.Label(body, text='Команды каждого варианта добавляются в списке команд под самим выбором: выберите строку «ВАРИАНТ …» и нажмите «Добавить». Чтобы запомнить выбор, включите в варианте локальный или общий переключатель.', wraplength=520, justify='left').grid(row=6, column=0, columnspan=3, sticky='w', pady=6)
            face_fields(7)
            style_fields(10)
        elif t == 'separator':
            ttk.Label(body, text='Визуальная разделительная строка. Ничего не выполняет.').pack(pady=12)
        elif t in ('switch', 'self_switch'):
            choices = options(p)[1:] if t == 'switch' else ['A', 'B', 'C', 'D']
            value = label(p, c.get('flag', '')) if t == 'switch' else c.get('flag', 'A')
            field(0, 'flag', 'Переключатель', value if value in choices else choices[0] if choices else '', choices)
            field(1, 'operation', 'Действие', {'on': 'Включить', 'off': 'Выключить', 'toggle': 'Переключить'}.get(c.get('operation'), 'Включить'), ['Включить', 'Выключить', 'Переключить'])
        elif t == 'variable':
            choices = var_options(p)[1:]
            value = var_label(p, c.get('var', ''))
            field(0, 'var', 'Переменная', value if value in choices else choices[0] if choices else '', choices)
            field(1, 'operation', 'Действие', {'set': 'Установить', 'add': 'Прибавить', 'sub': 'Вычесть'}.get(c.get('operation'), 'Установить'), ['Установить', 'Прибавить', 'Вычесть'])
            field(2, 'amount', 'Число', c.get('value', 0))
            ttk.Label(body, text='Переменные создаются в меню Сцена → Переменные…').grid(row=3, column=0, columnspan=2, sticky='w', pady=8)
        elif t in ('give_item', 'take_item'):
            choices = item_options(p)[1:]
            current = item_label(p, c.get('item', ''))
            field(0, 'item', 'Предмет', current if current in choices else choices[0] if choices else '', choices)
            field(1, 'count', 'Количество', c.get('count', 1))
            ttk.Label(body, text='Предметы создаются в меню Ресурсы → Предметы…').grid(row=2, column=0, columnspan=2, sticky='w', pady=8)
        elif t == 'transfer':
            field(0, 'target', 'Карта', c.get('target', a.world.map_id), list(p['maps']))
            field(1, 'tx', 'Клетка X', c.get('tx', 1))
            field(2, 'ty', 'Клетка Y', c.get('ty', 1))
            field(3, 'direction', 'Направление 0↓1←2→3↑', c.get('direction', 0), ['0', '1', '2', '3'])
            field(4, 'fade', 'Переход', 'Затемнение' if c.get('fade', True) else 'Без эффекта', ['Затемнение', 'Без эффекта'])
            ttk.Button(body, text='Выбрать точку на карте…', command=pick_point).grid(row=5, column=1, sticky='w', pady=6)
        elif t == 'sound':
            file_field(0, 'file', 'Файл WAV', c.get('file', ''), [('WAV-звук', '*.wav')])
            field(1, 'volume', 'Громкость 0–100', c.get('volume', 100))
        elif t == 'show_image':
            file_field(0, 'file', 'Картинка или GIF', c.get('file', ''), [('Картинка или GIF', '*.png *.jpg *.jpeg *.gif')])
            field(1, 'transition', 'Появление', 'Плавно' if c.get('transition', 'fade') == 'fade' else 'Сразу', ['Плавно', 'Сразу'])
            field(2, 'duration', 'Длительность перехода, сек', c.get('duration', 0.5))
            field(3, 'fit', 'Размещение', FIT_NAMES.get(c.get('fit', 'auto'), FIT_NAMES['auto']), list(FIT_NAMES.values()))
            ttk.Label(body, text='Авто: если пропорции картинки близки к экрану, она заполняет его (края чуть обрезаются), иначе вписывается целиком.', wraplength=520, justify='left').grid(row=4, column=0, columnspan=3, sticky='w', pady=6)
        elif t == 'show_video':
            file_field(0, 'file', 'Видео MP4/WebM', c.get('file', ''), [('Видео', '*.mp4 *.webm *.avi')])
            field(1, 'transition', 'Появление', 'Плавно' if c.get('transition', 'fade') == 'fade' else 'Сразу', ['Плавно', 'Сразу'])
            field(2, 'duration', 'Длительность перехода, сек', c.get('duration', 0.5))
            field(3, 'fit', 'Размещение', FIT_NAMES.get(c.get('fit', 'auto'), FIT_NAMES['auto']), list(FIT_NAMES.values()))
            ttk.Label(body, text='Авто: если пропорции видео близки к экрану, оно заполняет его (края чуть обрезаются), иначе вписывается целиком.', wraplength=520, justify='left').grid(row=4, column=0, columnspan=3, sticky='w', pady=6)
        elif t == 'interactive':
            file_field(0, 'file', 'Фон (картинка)', c.get('background', ''), [('Картинка', '*.png *.jpg *.jpeg *.webp')])
            field(1, 'auto', 'Закрыть, когда слоёв не осталось', 'Да' if c.get('auto_close') else 'Нет', ['Нет', 'Да'])
            ttk.Button(body, text='Слои и команды…', command=open_layers).grid(row=2, column=1, sticky='w', pady=8)
            ttk.Label(body, text='Фон и слои-PNG показываются поверх карты. Мышь выделяет предмет по его контуру, клик запускает команды слоя, Esc закрывает картинку. Пока она открыта, событие ждёт.', wraplength=520, justify='left').grid(row=3, column=0, columnspan=3, sticky='w', pady=6)
        elif t == 'hide_image':
            ttk.Label(body, text='Убирает последнюю показанную картинку или видео.').pack(pady=12)
        elif t in ('hide_hero', 'show_hero'):
            field(0, 'seconds', 'Длительность, сек (0 — мгновенно)', c.get('seconds', 1.0))
            ttk.Label(body, text='Герой плавно исчезнет за указанное время и перестанет двигаться.' if t == 'hide_hero' else 'Герой плавно появится за указанное время.', wraplength=500).grid(row=1, column=0, columnspan=2, sticky='w', pady=8)
        elif t == 'save_game':
            field(0, 'mode', 'Как сохранять', 'Сразу в слот' if c.get('mode') == 'auto' else 'Окно выбора слота', ['Окно выбора слота', 'Сразу в слот'])
            field(1, 'slot', 'Слот для «Сразу в слот» (1–30)', c.get('slot', 1))
            ttk.Label(body, text='Игра ставится на паузу: откроется окно выбора слота или сохранение пройдёт тихо. После этого событие продолжится. После загрузки событие заново не запускается, поэтому ставьте сохранение в конце события. Для работы нужно включить меню игры.', wraplength=520, justify='left').grid(row=2, column=0, columnspan=3, sticky='w', pady=8)
        elif t == 'wait':
            field(0, 'seconds', 'Длительность, сек', c.get('seconds', 1.0))
            ttk.Label(body, text='Пауза перед следующей командой. Например: «Скрыть героя» → «Ожидание 1 с» → «Показать героя».', wraplength=500).grid(row=1, column=0, columnspan=2, sticky='w', pady=8)
        elif t in ('fade_out', 'fade_in'):
            field(0, 'seconds', 'Длительность, сек (0 — мгновенно)', c.get('seconds', 0.5))
            ttk.Label(body, text='Затемнение держится, пока вы не добавите «Осветлить экран / вспышка» или не закончится событие.' if t == 'fade_out' else 'Если экран уже затемнён — плавно возвращает картинку. Если нет — делает белую вспышку.', wraplength=500).grid(row=1, column=0, columnspan=2, sticky='w', pady=8)
        elif t == 'parallel':
            ttk.Label(body, text='Блок «Одновременно» запускает все команды внутри разом, не нужно ставить «И» между ними.\n\nПосле «ОК» выберите строку «ВНУТРИ БЛОКА…» в списке команд и добавляйте команды как обычно. Можно класть: текст или выбор (только один), звук, картинку, видео, скрыть/показать героя, затемнение, переключатели и переменные.\n\nПереключатели и переменные меняются сразу, остальное начинается одновременно.', wraplength=520, justify='left').pack(pady=12)
        elif t == 'and':
            ttk.Label(body, text='«Одновременно (И)» связывает команду НАД ней с командой ПОД ней: они выполняются в один момент.\n\nПримеры:\nПоказать текст → И → Показать картинку\nПоказать картинку → И → Показать текст\nПоказать текст → И → Проиграть звук\nЗатемнить экран → И → Скрыть героя\nОсветлить экран → И → Показать героя\n\nКартинка, показанная вместе с текстом, остаётся на следующих репликах до команды «Скрыть картинку» или до конца события.', wraplength=560, justify='left').pack(pady=12)
        else:
            cond = Condition(body, p, c.get('condition', {}))
            cond.frame.pack(fill='x')
            extra[0] = cond
            ttk.Checkbutton(body, text='Добавить ветку «ИНАЧЕ» (если условие не выполнено)', variable=else_on, command=toggle_else).pack(anchor='w', pady=(10, 4))
            ttk.Label(body, text='Без ветки «ИНАЧЕ» при невыполненном условии ничего не произойдёт.', wraplength=440, justify='left').pack(anchor='w')
        if t in ('text', 'choice'):
            preview_frame.pack(side='right', anchor='n')
            for var in values.values():
                var.trace_add('write', refresh_preview)
            if extra[0] is not None:
                extra[0].bind('<KeyRelease>', refresh_preview)
            refresh_preview()
        else:
            preview_frame.pack_forget()
        resize_for(t)
    kind.trace_add('write', rebuild)
    rebuild()

    def save():
        try:
            t = TYPES[kind.get()]
            n = dict(type=t)
            if t in ('text', 'comment'):
                n.update(text=extra[0].get('1.0', 'end-1c'))
                if t == 'text':
                    n['name'] = values['name'].get()
                    face = read_face()
                    if face:
                        n['face'] = face
                    speaker = next((k for k, ch in p.get('portraits', {}).items() if ch['name'] == values['speaker'].get()), None)
                    if speaker:
                        n['speaker'] = speaker
                    if cast_state['mode'] == 'set':
                        members = cast_members(p, cast_state['rows'])
                        if not members:
                            raise ValueError('Добавьте хотя бы одного участника или выберите «Убрать всех»')
                        n['cast'] = members
                    elif cast_state['mode'] == 'clear':
                        n['cast'] = []
                    style = dict(read_style() or {})
                    style.update(read_window())
                    if style:
                        n['style'] = style
            elif t == 'choice':
                labels = [row['var'].get().strip() for row in rows]
                if not 2 <= len(labels) <= MAX_CHOICES:
                    raise ValueError('Нужно от 2 до ' + str(MAX_CHOICES) + ' вариантов')
                if any((not text for text in labels)):
                    raise ValueError('Заполните названия всех вариантов')
                if any((len(text) > 60 for text in labels)):
                    raise ValueError('Название варианта длиннее 60 символов')
                n.update(name=values['name'].get(), text=extra[0].get('1.0', 'end-1c'), options=[dict(label=text, commands=row['commands']) for text, row in zip(labels, rows)])
                if cancel['on'].get():
                    n['cancel'] = cancel['commands']
                face = read_face()
                if face:
                    n['face'] = face
                style = read_style()
                if style:
                    n['style'] = style
            elif t == 'show_portrait':
                chars = p.get('portraits', {})
                cid = next((k for k, ch in chars.items() if ch['name'] == values['pchar'].get()), None)
                if cid is None:
                    raise ValueError('Сначала создайте персонажа: Ресурсы → Крупные спрайты…')
                ref = dict(id=cid)
                pose = next((s['id'] for s in chars[cid]['poses'] if s['name'] == values['ppose'].get()), None)
                if pose:
                    ref['pose'] = pose
                n['portrait'] = ref
                preset = next((k for k, label in PRESET_LABELS.items() if label == values['ppreset'].get()), '')
                if preset:
                    n['preset'] = preset
            elif t == 'hide_portrait':
                chars = p.get('portraits', {})
                n['char'] = next((k for k, ch in chars.items() if ch['name'] == values['pchar'].get()), 'all')
            elif t == 'separator':
                pass
            elif t in ('switch', 'self_switch'):
                flag = get_key(values['flag'].get()) if t == 'switch' else values['flag'].get()
                if not flag:
                    raise ValueError('Сначала создайте переключатель кнопкой в редакторе события')
                n.update(flag=flag, operation={'Включить': 'on', 'Выключить': 'off', 'Переключить': 'toggle'}[values['operation'].get()])
            elif t == 'variable':
                key = get_key(values['var'].get())
                if not key:
                    raise ValueError('Сначала создайте переменную: Сцена → Переменные…')
                n.update(var=key, operation={'Установить': 'set', 'Прибавить': 'add', 'Вычесть': 'sub'}[values['operation'].get()], value=int(values['amount'].get().strip()))
            elif t in ('give_item', 'take_item'):
                key = get_key(values['item'].get())
                if not key:
                    raise ValueError('Сначала создайте предмет: Ресурсы → Предметы…')
                count = int(values['count'].get().strip())
                if not 1 <= count <= 999:
                    raise ValueError('Количество должно быть от 1 до 999')
                n.update(item=key, count=count)
            elif t == 'transfer':
                n.update(target=values['target'].get(), tx=int(values['tx'].get()), ty=int(values['ty'].get()), direction=int(values['direction'].get()))
                n['fade'] = values['fade'].get() == 'Затемнение'
                m = p['maps'][n['target']]
                if not (0 <= n['tx'] < m['width'] and 0 <= n['ty'] < m['height']):
                    raise ValueError('Точка вне карты')
            elif t == 'sound':
                file = values['file'].get().strip()
                if not file:
                    raise ValueError('Выберите WAV-файл')
                volume = int(values['volume'].get())
                if not 0 <= volume <= 100:
                    raise ValueError('Громкость должна быть от 0 до 100')
                n.update(file=file, volume=volume)
            elif t in ('show_image', 'show_video'):
                file = values['file'].get().strip()
                if not file:
                    raise ValueError('Выберите файл')
                duration = float(values['duration'].get())
                if not 0.05 <= duration <= 5:
                    raise ValueError('Длительность перехода должна быть от 0,05 до 5 секунд')
                n.update(file=file, transition='fade' if values['transition'].get() == 'Плавно' else 'none', duration=duration, fit=next((k for k, v in FIT_NAMES.items() if v == values['fit'].get()), 'auto'))
            elif t == 'save_game':
                slot = int(values['slot'].get())
                if not 1 <= slot <= 30:
                    raise ValueError('Слот должен быть от 1 до 30')
                n.update(mode='auto' if values['mode'].get() == 'Сразу в слот' else 'window', slot=slot)
            elif t in ('hide_hero', 'show_hero', 'wait', 'fade_out', 'fade_in'):
                seconds = float(values['seconds'].get().replace(',', '.'))
                if not 0 <= seconds <= 10:
                    raise ValueError('Длительность должна быть от 0 до 10 секунд')
                n['seconds'] = seconds
            elif t == 'parallel':
                n['commands'] = copy.deepcopy(c.get('commands', []))
            elif t == 'interactive':
                background = values['file'].get().strip()
                if not background:
                    raise ValueError('Выберите фоновую картинку')
                if not scene_state['layers']:
                    raise ValueError('Добавьте хотя бы один слой: кнопка «Слои и команды…»')
                n.update(background=background, auto_close=values['auto'].get() == 'Да', layers=copy.deepcopy(scene_state['layers']))
            elif t in ('hide_image', 'and'):
                pass
            else:
                n.update(condition=extra[0].get(), then=copy.deepcopy(c.get('then', [])), has_else=bool(else_on.get()), **{'else': copy.deepcopy(c.get('else', [])) if else_on.get() else []})
            result[0] = n
            w.destroy()
        except Exception as exc:
            messagebox.showerror('Команда', str(exc), parent=w)
    ttk.Button(footer, text='ОК', command=save).pack(side='left')
    ttk.Button(footer, text='Отмена', command=w.destroy).pack(side='right')
    wait(a, w)
    return result[0]
