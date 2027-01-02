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
from support.i18n import _

MAX_CHOICES = 10
FIT_NAMES = {'auto': _('Авто (по пропорциям экрана)'), 'fit': _('Вписать целиком'), 'cover': _('Заполнить экран (края обрежутся)'), 'stretch': _('Растянуть на весь экран')}
POS_NAMES = {'bottom': _('Снизу'), 'center': _('По центру'), 'top': _('Сверху')}
SIDE_NAMES = {'left': _('Слева'), 'right': _('Справа')}
PRESET_LABELS = {'': _('Как у спрайта'), 'gray': _('Чёрно-белый'), 'sepia': _('Сепия'), 'dark': _('Тёмный'), 'red': _('Красноватый (гнев)'), 'blue': _('Синеватый (холод)'), 'ghost': _('Полупрозрачный (призрак)')}
POSE_MAIN = _('(основной спрайт)')
ALL_PORTRAITS = _('Все портреты')
NO_SPEAKER = _('Никто (без подсветки)')
LEGACY_TYPES = ('show_portrait', 'hide_portrait')
WINDOW_FIELDS = (('opacity', _('Прозрачность фона, %'), 0, 100), ('height', _('Высота окна'), 60, 400), ('margin', _('Отступ от краёв (ширина окна)'), 0, 120))
CAST_MODES = {'keep': _('Не менять (оставить как было)'), 'set': _('Задать состав'), 'clear': _('Убрать всех')}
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
            raise ValueError(_('Выберите персонажа в каждой строке состава или удалите пустую строку'))
        if cid in seen:
            raise ValueError(_('Персонаж «{0}» указан в составе дважды').format(chars[cid]['name']))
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
TYPES = {_('Общий переключатель'): 'switch', _('Локальный переключатель'): 'self_switch', _('Переменная (число)'): 'variable', _('Дать предмет'): 'give_item', _('Забрать предмет'): 'take_item', _('Показать текст'): 'text', _('Выбор (варианты ответа)'): 'choice', _('Если / Иначе'): 'if', _('Блок «Одновременно»'): 'parallel', _('Перейти на локацию'): 'transfer', _('Ожидание'): 'wait', _('Проиграть звук'): 'sound', _('Показать картинку'): 'show_image', _('Показать видео'): 'show_video', _('Скрыть картинку'): 'hide_image', _('Скрыть героя'): 'hide_hero', _('Показать героя'): 'show_hero', _('Затемнить экран'): 'fade_out', _('Осветлить экран / вспышка'): 'fade_in', _('Сохранить игру'): 'save_game', _('Одновременно (И)'): 'and', _('Интерактивная картинка'): 'interactive', _('Показать портрет'): 'show_portrait', _('Убрать портрет'): 'hide_portrait', _('Комментарий'): 'comment', _('Разделитель'): 'separator'}

def edit(a, p, old=None):
    c = copy.deepcopy(old) if old else dict(type=next(iter(TYPES.values())))
    result = [None]
    w = tk.Toplevel(a.window)
    w.withdraw()
    w.title(_('Команда'))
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
    ttk.Label(preview_frame, text=_('Так будет выглядеть окно')).pack(anchor='w')
    preview_label = tk.Label(preview_frame)
    preview_label.pack()
    insert_var = tk.StringVar()
    ttk.Label(preview_frame, text=_('Вставить значение переменной в текст:')).pack(anchor='w', pady=(12, 2))
    insert_box = ttk.Combobox(preview_frame, textvariable=insert_var, values=var_options(p)[1:], state='readonly', width=40)
    insert_box.pack(anchor='w')

    def insert_variable():
        key = get_key(insert_var.get())
        if key and extra[0] is not None:
            extra[0].insert('insert', '{' + key + '}')
            extra[0].focus_set()
            refresh_preview()
    ttk.Button(preview_frame, text=_('Вставить в текст'), command=insert_variable).pack(anchor='w', pady=4)
    ttk.Label(preview_frame, text=_('В игре {var_001} заменится текущим числом.'), wraplength=420).pack(anchor='w')
    traced = set()
    values = {}
    extra = [None]
    cast_state = dict(mode='keep' if c.get('cast') is None else ('set' if c['cast'] else 'clear'), rows=cast_var_rows(p, c.get('cast') or []))
    def shown_label(value):
        from support.i18n import current_language
        from project import translations as tr_mod
        code = tr_mod.editing_language(p, current_language())
        if not code or c.get('type') != 'choice':
            return value
        return tr_mod.translate(p, code, value)

    rows = [dict(var=tk.StringVar(value=shown_label(o.get('label', ''))), orig=o.get('label', ''), commands=copy.deepcopy(o.get('commands', []))) for o in c.get('options', [])]
    if not rows:
        rows = [dict(var=tk.StringVar(value=_('Да')), commands=[]), dict(var=tk.StringVar(value=_('Нет')), commands=[])]
    else_on = tk.BooleanVar(value=bool(c.get('has_else', bool(c.get('else')))))
    cancel = dict(on=tk.BooleanVar(value=c.get('cancel') is not None), commands=copy.deepcopy(c.get('cancel') or []))

    def field(row, key, text, value, choices=None):
        ttk.Label(body, text=text).grid(row=row, column=0, sticky='w', padx=(0, 16), pady=8)
        var = tk.StringVar(value=str(value))
        values[key] = var
        widget = ttk.Combobox(body, textvariable=var, values=choices, state='readonly', width=44) if choices is not None else ttk.Entry(body, textvariable=var, width=44)
        widget.grid(row=row, column=1, pady=8, sticky='w')
        return widget

    def face_fields(row):
        faces = p.get('faces', {})
        ref = c.get('face') or {}
        current = faces.get(ref.get('id'))
        face_widget = field(row, 'face_id', _('Аватарка'), current['name'] if current else _('Нет'), [_('Нет')] + [f['name'] for f in faces.values()])
        names = [e['name'] for e in current['emotions']] if current else []
        chosen = next((e['name'] for e in (current or {}).get('emotions', []) if e['id'] == ref.get('emotion')), names[0] if names else '')
        emotion_widget = field(row + 1, 'face_emotion', _('Эмоция'), chosen, names)
        ttk.Label(body, text=_('Аватарки и эмоции создаются в меню Ресурсы → Аватарки и эмоции…')).grid(row=row + 2, column=0, columnspan=3, sticky='w')

        def update(*_ignored):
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
            face_widget['values'] = [_('Нет')] + [f['name'] for f in fresh.values()]
            values['face_id'].set(fresh[before]['name'] if before in fresh else _('Нет'))
            update()
            if keep in list(emotion_widget['values']):
                values['face_emotion'].set(keep)
        ttk.Button(body, text=_('Редактировать…'), command=edit_faces).grid(row=row, column=2, padx=4)

    def read_face():
        faces = p.get('faces', {})
        name = values['face_id'].get()
        fid, face = next(((k, f) for k, f in faces.items() if f['name'] == name), (None, None))
        if face is None:
            return None
        eid = next((e['id'] for e in face['emotions'] if e['name'] == values['face_emotion'].get()), None)
        if eid is None:
            raise ValueError(_('Выберите эмоцию аватарки (добавьте её в Ресурсы → Аватарки и эмоции…)'))
        return dict(id=fid, emotion=eid)

    def style_fields(row):
        s = c.get('style', {})
        ttk.Label(body, text=_('Окно этой реплики (пусто — как в настройках проекта)')).grid(row=row, column=0, columnspan=3, sticky='w', pady=(12, 2))
        field(row + 1, 'st_position', _('Положение окна'), POS_NAMES.get(s.get('position'), _('Как в проекте')), [_('Как в проекте')] + list(POS_NAMES.values()))
        field(row + 2, 'st_face_side', _('Сторона аватарки'), SIDE_NAMES.get(s.get('face_side'), _('Как в проекте')), [_('Как в проекте')] + list(SIDE_NAMES.values()))
        field(row + 3, 'st_text_color', _('Цвет текста, #rrggbb'), s.get('text_color', ''))
        field(row + 4, 'st_name_color', _('Цвет имени, #rrggbb'), s.get('name_color', ''))
        field(row + 5, 'st_speed', _('Печать, символов/с'), s.get('speed', ''))
        for shift_row, color_key in ((3, 'st_text_color'), (4, 'st_name_color')):
            def choose_color(var=values[color_key]):
                current = var.get().strip()
                start = current if len(current) == 7 and current.startswith('#') else None
                chosen = colorchooser.askcolor(color=start, parent=w)
                if chosen and chosen[1]:
                    var.set(chosen[1])
            ttk.Button(body, text=_('Выбрать…'), command=choose_color).grid(row=row + shift_row, column=2, padx=4)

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

    voice_vars = {}

    def voice_fields(row):
        from project import translations as tr_mod
        main = p.get('main_language') or tr_mod.MAIN
        langs = [main] + [x for x in tr_mod.available(p) if x != main]
        saved = c.get('voice') or {}
        voice_vars.clear()
        ttk.Label(body, text=_('Озвучка реплики по языкам (необязательно)')).grid(
            row=row, column=0, columnspan=3, sticky='w', pady=(14, 2))
        for i, code in enumerate(langs):
            r = row + 1 + i
            title = code.upper() + (' ' + _('(основной)') if code == main else '')
            ttk.Label(body, text=title).grid(row=r, column=0, sticky='w', pady=3)
            var = tk.StringVar(value=str(saved.get(code, '')))
            voice_vars[code] = var
            ttk.Entry(body, textvariable=var, width=44).grid(row=r, column=1, pady=3, sticky='w')

            def choose(v=var):
                name = filedialog.askopenfilename(parent=w, filetypes=[(_('Аудио'), '*.wav *.ogg *.mp3')])
                if name:
                    v.set(name)
            ttk.Button(body, text=_('Выбрать…'), command=choose).grid(row=r, column=2, padx=4)
        ttk.Label(body, text=_('Файл звучит, когда показывается эта реплика, на языке игры. Если для языка файла нет — тишина. Файлы попадут в собранную игру автоматически.'),
                  wraplength=520, justify='left').grid(row=row + 1 + len(langs), column=0, columnspan=3, sticky='w', pady=6)


    def file_field(row, key, text, value, patterns):
        ttk.Label(body, text=text).grid(row=row, column=0, sticky='w', padx=(0, 16), pady=8)
        var = tk.StringVar(value=str(value))
        values[key] = var
        ttk.Entry(body, textvariable=var, width=44).grid(row=row, column=1, pady=8, sticky='w')
        def choose():
            name = filedialog.askopenfilename(parent=w, filetypes=patterns)
            if name:
                var.set(name)
        ttk.Button(body, text=_('Выбрать…'), command=choose).grid(row=row, column=2, padx=(12, 0), pady=8, sticky='w')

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
        add = ttk.Button(controls, text=_('Добавить вариант'), command=lambda: add_row(holder, controls))
        add.pack(side='left')
        ttk.Label(controls, text=_('  (от 2 до {0})').format(str(MAX_CHOICES))).pack(side='left')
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
            messagebox.showinfo(_('Выбор'), _('Нужно минимум два варианта.'), parent=w)
            return
        if rows[i]['commands'] and (not messagebox.askyesno(_('Выбор'), _('У этого варианта есть команды. Удалить вариант вместе с ними?'), parent=w)):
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

    def refresh_preview(*_ignored):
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
                raise ValueError(_('{0}: нужно целое число').format(label))
            if not low <= number <= high:
                raise ValueError(_('{0}: от {1} до {2}').format(label, str(low), str(high)))
            result[key] = number
        return result

    def open_library():
        from editor.portraits_ui import show as show_library
        from editor.modal import wait
        wait(a, show_library(a))
        side_blocks(True)

    def side_blocks(trace=False, host=None):
        chars = p.get('portraits', {})
        names = [ch['name'] for ch in chars.values()]
        kept = {k: values[k].get() for k in ('speaker', 'st_opacity', 'st_height', 'st_margin') if k in values}
        if cast_ui['box'] is not None:
            cast_ui['box'].destroy()
        cast_state['rows'] = [r for r in cast_state['rows'] if r['char'].get() in names]
        box = ttk.Frame(host or preview_frame)
        cast_ui['box'] = box
        box.pack(anchor='w', fill='x', pady=(10, 0), padx=(12, 0))
        fresh = []
        window = ttk.LabelFrame(box, text=_('Окно этой реплики (пусто — как в проекте)'), padding=6)
        window.pack(fill='x')
        override = c.get('style') or {}
        for i, (key, label, low, high) in enumerate(WINDOW_FIELDS):
            ttk.Label(window, text=label + ' (' + str(low) + '–' + str(high) + ')').grid(row=i, column=0, sticky='w', pady=2)
            var = tk.StringVar(value=kept.get('st_' + key, str(override.get(key, ''))))
            values['st_' + key] = var
            fresh.append(var)
            ttk.Entry(window, textvariable=var, width=7).grid(row=i, column=1, padx=6, pady=2)
        cast = ttk.LabelFrame(box, text=_('Кто на сцене (крупные спрайты)'), padding=6)
        cast.pack(fill='x', pady=(8, 0))
        if not chars:
            ttk.Label(cast, text=_('Персонажей пока нет.')).pack(anchor='w')
            ttk.Button(cast, text=_('Крупные спрайты…'), command=open_library).pack(anchor='w', pady=4)
        else:
            mode_var = tk.StringVar(value=CAST_MODES[cast_state['mode']])
            values['cast_mode'] = mode_var
            fresh.append(mode_var)
            ttk.Combobox(cast, textvariable=mode_var, values=list(CAST_MODES.values()), state='readonly', width=30).grid(row=0, column=0, columnspan=2, sticky='w')
            holder = ttk.Frame(cast)
            holder.grid(row=1, column=0, columnspan=2, sticky='w', pady=4)
            buttons = ttk.Frame(cast)
            buttons.grid(row=2, column=0, columnspan=2, sticky='w')
            library_button = ttk.Button(buttons, text=_('Крупные спрайты…'), command=open_library)
            library_button.pack(side='left')
            adder = ttk.Button(buttons, text=_('Добавить участника'))
            adder.pack(side='left', padx=(0, 6), before=library_button)
            ttk.Label(cast, text=_('Говорит')).grid(row=3, column=0, sticky='w', pady=(6, 0))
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

            def mode_changed(*_ignored):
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
            if not messagebox.askyesno(_('Команда'), _('В ветке «ИНАЧЕ» есть команды. Убрать ветку вместе с ними?'), parent=w):
                else_on.set(True)

    def rebuild(*_ignored):
        nonlocal body
        for child in body.winfo_children():
            child.destroy()
        values.clear()
        if cast_ui['box'] is not None:
            cast_ui['box'].destroy()
            cast_ui['box'] = None
        extra[0] = None
        scroll.canvas.yview_moveto(0)
        t = TYPES[kind.get()]
        body.configure(padding=(0, 0, 0, 0) if t == 'text' else (12, 10, 12, 10))
        if t in ('text', 'comment'):
            if t == 'text':
                host = body
                book = ttk.Notebook(host)
                book.pack(fill='both', expand=True, pady=4)
                tab_text = ttk.Frame(book, padding=(12, 10, 12, 10))
                tab_sprites = ttk.Frame(book, padding=(12, 10, 12, 10))
                tab_voice = ttk.Frame(book, padding=(12, 10, 12, 10))
                book.add(tab_text, text=_('Текст'))
                book.add(tab_sprites, text=_('Крупные спрайты'))
                book.add(tab_voice, text=_('Озвучка'))
                body = tab_text
                field(0, 'name', _('Имя'), shown_text(c.get('name', '')))
            ttk.Label(body, text=_('Текст') if t == 'text' else _('Заметка')).grid(row=1, column=0, sticky='nw', pady=6, padx=(0, 8))
            text = tk.Text(body, width=56, height=14, wrap='word', font=('Segoe UI', 11))
            text.grid(row=1, column=1, columnspan=2, pady=6, sticky='w')
            text.insert('1.0', shown_text(c.get('text', '')))
            extra[0] = text
            if t == 'text':
                face_fields(2)
                style_fields(5)
                body = tab_sprites
                side_blocks(host=tab_sprites)
                body = tab_voice
                voice_fields(0)
                body = host
            else:
                ttk.Label(body, text=_('Заметка для автора: в игре не показывается и ничего не делает. Нужна, чтобы подписать кусок события (например, «Здесь начинается квест»).'), wraplength=520, justify='left').grid(row=2, column=0, columnspan=3, sticky='w', pady=6)
        elif t == 'show_portrait':
            chars = p.get('portraits', {})
            names = [ch['name'] for ch in chars.values()]
            ref = c.get('portrait') or {}
            current = chars.get(ref.get('id'))
            first = current['name'] if current else (names[0] if names else '')

            def pose_names(name):
                ch = next((x for x in chars.values() if x['name'] == name), None)
                return [POSE_MAIN] + ([s['name'] for s in ch['poses']] if ch else [])
            field(0, 'pchar', _('Персонаж'), first, names)
            chosen = next((s['name'] for s in (current or {}).get('poses', []) if s['id'] == ref.get('pose')), POSE_MAIN)
            pose_widget = field(1, 'ppose', _('Спрайт'), chosen, pose_names(first))
            field(2, 'ppreset', _('Фильтр на время показа'), PRESET_LABELS.get(c.get('preset') or '', PRESET_LABELS['']), list(PRESET_LABELS.values()))
            ttk.Label(body, text=_('Персонажи и спрайты создаются в меню Ресурсы → Крупные спрайты…  Повторная команда для того же персонажа меняет его спрайт. Если спрайт не выбран, показывается основной.'), wraplength=520, justify='left').grid(row=3, column=0, columnspan=3, sticky='w', pady=6)

            def update_poses(*_ignored):
                pose_widget['values'] = pose_names(values['pchar'].get())
                values['ppose'].set(POSE_MAIN)
            values['pchar'].trace_add('write', update_poses)
        elif t == 'hide_portrait':
            chars = p.get('portraits', {})
            current = chars.get(c.get('char'))
            field(0, 'pchar', _('Кого убрать'), current['name'] if current else ALL_PORTRAITS, [ALL_PORTRAITS] + [ch['name'] for ch in chars.values()])
        elif t == 'choice':
            field(0, 'name', _('Имя'), shown_text(c.get('name', '')))
            ttk.Label(body, text=_('Вопрос или реплика')).grid(row=1, column=0, sticky='nw', pady=6, padx=(0, 8))
            text = tk.Text(body, width=56, height=7, wrap='word', font=('Segoe UI', 11))
            text.grid(row=1, column=1, columnspan=2, pady=6, sticky='w')
            text.insert('1.0', shown_text(c.get('text', '')))
            extra[0] = text
            ttk.Label(body, text=_('Варианты ответа')).grid(row=3, column=0, sticky='nw', pady=6, padx=(0, 8))
            holder = ttk.Frame(body)
            holder.grid(row=3, column=1, sticky='w', pady=2)
            controls = ttk.Frame(body)
            controls.grid(row=4, column=1, sticky='w', pady=6)
            draw_rows(holder, controls)
            ttk.Checkbutton(body, text=_('Можно отменить (Escape)'), variable=cancel['on']).grid(row=5, column=0, columnspan=3, sticky='w', pady=4)
            ttk.Label(body, text=_('Команды каждого варианта добавляются в списке команд под самим выбором: выберите строку «ВАРИАНТ …» и нажмите «Добавить». Чтобы запомнить выбор, включите в варианте локальный или общий переключатель.'), wraplength=520, justify='left').grid(row=6, column=0, columnspan=3, sticky='w', pady=6)
            face_fields(7)
            style_fields(10)
        elif t == 'separator':
            ttk.Label(body, text=_('Визуальная разделительная строка. Ничего не выполняет.')).pack(pady=12)
        elif t in ('switch', 'self_switch'):
            choices = options(p)[1:] if t == 'switch' else ['A', 'B', 'C', 'D']
            value = label(p, c.get('flag', '')) if t == 'switch' else c.get('flag', 'A')
            field(0, 'flag', _('Переключатель'), value if value in choices else choices[0] if choices else '', choices)
            field(1, 'operation', _('Действие'), {'on': _('Включить'), 'off': _('Выключить'), 'toggle': _('Переключить')}.get(c.get('operation'), _('Включить')), [_('Включить'), _('Выключить'), _('Переключить')])
        elif t == 'variable':
            choices = var_options(p)[1:]
            value = var_label(p, c.get('var', ''))
            field(0, 'var', _('Переменная'), value if value in choices else choices[0] if choices else '', choices)
            field(1, 'operation', _('Действие'), {'set': _('Установить'), 'add': _('Прибавить'), 'sub': _('Вычесть')}.get(c.get('operation'), _('Установить')), [_('Установить'), _('Прибавить'), _('Вычесть')])
            field(2, 'amount', _('Число'), c.get('value', 0))
            ttk.Label(body, text=_('Переменные создаются в меню Сцена → Переменные…')).grid(row=3, column=0, columnspan=2, sticky='w', pady=8)
        elif t in ('give_item', 'take_item'):
            choices = item_options(p)[1:]
            current = item_label(p, c.get('item', ''))
            field(0, 'item', _('Предмет'), current if current in choices else choices[0] if choices else '', choices)
            field(1, 'count', _('Количество'), c.get('count', 1))
            ttk.Label(body, text=_('Предметы создаются в меню Ресурсы → Предметы…')).grid(row=2, column=0, columnspan=2, sticky='w', pady=8)
        elif t == 'transfer':
            field(0, 'target', _('Карта'), c.get('target', a.world.map_id), list(p['maps']))
            field(1, 'tx', _('Клетка X'), c.get('tx', 1))
            field(2, 'ty', _('Клетка Y'), c.get('ty', 1))
            field(3, 'direction', _('Направление 0↓1←2→3↑'), c.get('direction', 0), ['0', '1', '2', '3'])
            field(4, 'fade', _('Переход'), _('Затемнение') if c.get('fade', True) else _('Без эффекта'), [_('Затемнение'), _('Без эффекта')])
            ttk.Button(body, text=_('Выбрать точку на карте…'), command=pick_point).grid(row=5, column=1, sticky='w', pady=6)
        elif t == 'sound':
            file_field(0, 'file', _('Файл WAV'), c.get('file', ''), [(_('WAV-звук'), '*.wav')])
            field(1, 'volume', _('Громкость 0–100'), c.get('volume', 100))
        elif t == 'show_image':
            file_field(0, 'file', _('Картинка или GIF'), c.get('file', ''), [(_('Картинка или GIF'), '*.png *.jpg *.jpeg *.gif')])
            field(1, 'transition', _('Появление'), _('Плавно') if c.get('transition', 'fade') == 'fade' else _('Сразу'), [_('Плавно'), _('Сразу')])
            field(2, 'duration', _('Длительность перехода, сек'), c.get('duration', 0.5))
            field(3, 'fit', _('Размещение'), FIT_NAMES.get(c.get('fit', 'auto'), FIT_NAMES['auto']), list(FIT_NAMES.values()))
            ttk.Label(body, text=_('Авто: если пропорции картинки близки к экрану, она заполняет его (края чуть обрезаются), иначе вписывается целиком.'), wraplength=520, justify='left').grid(row=4, column=0, columnspan=3, sticky='w', pady=6)
        elif t == 'show_video':
            file_field(0, 'file', _('Видео MP4/WebM'), c.get('file', ''), [(_('Видео'), '*.mp4 *.webm *.avi')])
            field(1, 'transition', _('Появление'), _('Плавно') if c.get('transition', 'fade') == 'fade' else _('Сразу'), [_('Плавно'), _('Сразу')])
            field(2, 'duration', _('Длительность перехода, сек'), c.get('duration', 0.5))
            field(3, 'fit', _('Размещение'), FIT_NAMES.get(c.get('fit', 'auto'), FIT_NAMES['auto']), list(FIT_NAMES.values()))
            ttk.Label(body, text=_('Авто: если пропорции видео близки к экрану, оно заполняет его (края чуть обрезаются), иначе вписывается целиком.'), wraplength=520, justify='left').grid(row=4, column=0, columnspan=3, sticky='w', pady=6)
        elif t == 'interactive':
            file_field(0, 'file', _('Фон (картинка)'), c.get('background', ''), [(_('Картинка'), '*.png *.jpg *.jpeg *.webp')])
            field(1, 'auto', _('Закрыть, когда слоёв не осталось'), _('Да') if c.get('auto_close') else _('Нет'), [_('Нет'), _('Да')])
            ttk.Button(body, text=_('Слои и команды…'), command=open_layers).grid(row=2, column=1, sticky='w', pady=8)
            ttk.Label(body, text=_('Фон и слои-PNG показываются поверх карты. Мышь выделяет предмет по его контуру, клик запускает команды слоя, Esc закрывает картинку. Пока она открыта, событие ждёт.'), wraplength=520, justify='left').grid(row=3, column=0, columnspan=3, sticky='w', pady=6)
        elif t == 'hide_image':
            ttk.Label(body, text=_('Убирает последнюю показанную картинку или видео.')).pack(pady=12)
        elif t in ('hide_hero', 'show_hero'):
            field(0, 'seconds', _('Длительность, сек (0 — мгновенно)'), c.get('seconds', 1.0))
            ttk.Label(body, text=_('Герой плавно исчезнет за указанное время и перестанет двигаться.') if t == 'hide_hero' else _('Герой плавно появится за указанное время.'), wraplength=500).grid(row=1, column=0, columnspan=2, sticky='w', pady=8)
        elif t == 'save_game':
            field(0, 'mode', _('Как сохранять'), _('Сразу в слот') if c.get('mode') == 'auto' else _('Окно выбора слота'), [_('Окно выбора слота'), _('Сразу в слот')])
            field(1, 'slot', _('Слот для «Сразу в слот» (1–30)'), c.get('slot', 1))
            ttk.Label(body, text=_('Игра ставится на паузу: откроется окно выбора слота или сохранение пройдёт тихо. После этого событие продолжится. После загрузки событие заново не запускается, поэтому ставьте сохранение в конце события. Для работы нужно включить меню игры.'), wraplength=520, justify='left').grid(row=2, column=0, columnspan=3, sticky='w', pady=8)
        elif t == 'wait':
            field(0, 'seconds', _('Длительность, сек'), c.get('seconds', 1.0))
            ttk.Label(body, text=_('Пауза перед следующей командой. Например: «Скрыть героя» → «Ожидание 1 с» → «Показать героя».'), wraplength=500).grid(row=1, column=0, columnspan=2, sticky='w', pady=8)
        elif t in ('fade_out', 'fade_in'):
            field(0, 'seconds', _('Длительность, сек (0 — мгновенно)'), c.get('seconds', 0.5))
            ttk.Label(body, text=_('Затемнение держится, пока вы не добавите «Осветлить экран / вспышка» или не закончится событие.') if t == 'fade_out' else _('Если экран уже затемнён — плавно возвращает картинку. Если нет — делает белую вспышку.'), wraplength=500).grid(row=1, column=0, columnspan=2, sticky='w', pady=8)
        elif t == 'parallel':
            ttk.Label(body, text=_('Блок «Одновременно» запускает все команды внутри разом, не нужно ставить «И» между ними.\n\nПосле «ОК» выберите строку «ВНУТРИ БЛОКА…» в списке команд и добавляйте команды как обычно. Можно класть: текст или выбор (только один), звук, картинку, видео, скрыть/показать героя, затемнение, переключатели и переменные.\n\nПереключатели и переменные меняются сразу, остальное начинается одновременно.'), wraplength=520, justify='left').pack(pady=12)
        elif t == 'and':
            ttk.Label(body, text=_('«Одновременно (И)» связывает команду НАД ней с командой ПОД ней: они выполняются в один момент.\n\nПримеры:\nПоказать текст → И → Показать картинку\nПоказать картинку → И → Показать текст\nПоказать текст → И → Проиграть звук\nЗатемнить экран → И → Скрыть героя\nОсветлить экран → И → Показать героя\n\nКартинка, показанная вместе с текстом, остаётся на следующих репликах до команды «Скрыть картинку» или до конца события.'), wraplength=560, justify='left').pack(pady=12)
        else:
            cond = Condition(body, p, c.get('condition', {}))
            cond.frame.pack(fill='x')
            extra[0] = cond
            ttk.Checkbutton(body, text=_('Добавить ветку «ИНАЧЕ» (если условие не выполнено)'), variable=else_on, command=toggle_else).pack(anchor='w', pady=(10, 4))
            ttk.Label(body, text=_('Без ветки «ИНАЧЕ» при невыполненном условии ничего не произойдёт.'), wraplength=440, justify='left').pack(anchor='w')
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
    def edit_language():
        from support.i18n import current_language
        from project import translations as tr_mod
        return tr_mod.editing_language(p, current_language())

    def shown_text(value):
        code = edit_language()
        if not code or c.get('type') not in ('text', 'choice'):
            return value
        from project import translations as tr_mod
        return tr_mod.translate(p, code, value)

    def put_text(field_name, value, node):
        code = edit_language()
        original = c.get(field_name, '')
        if not code or c.get('type') not in ('text', 'choice') or node.get('type') != c.get('type') or not original:
            return value
        from project import translations as tr_mod
        tr_mod.store(p, code, original, value)
        return original

    def keep_label(value, row):
        code = edit_language()
        original = row.get('orig', '')
        if not code or c.get('type') != 'choice' or not original:
            return value
        from project import translations as tr_mod
        tr_mod.store(p, code, original, value)
        return original

    kind.trace_add('write', rebuild)
    rebuild()

    def save():
        try:
            t = TYPES[kind.get()]
            n = dict(type=t)
            if t in ('text', 'comment'):
                n.update(text=put_text('text', extra[0].get('1.0', 'end-1c'), n))
                if t == 'text':
                    n['name'] = put_text('name', values['name'].get(), n)
                    face = read_face()
                    if face:
                        n['face'] = face
                    speaker = next((k for k, ch in p.get('portraits', {}).items() if ch['name'] == values['speaker'].get()), None)
                    if speaker:
                        n['speaker'] = speaker
                    if cast_state['mode'] == 'set':
                        members = cast_members(p, cast_state['rows'])
                        if not members:
                            raise ValueError(_('Добавьте хотя бы одного участника или выберите «Убрать всех»'))
                        n['cast'] = members
                    elif cast_state['mode'] == 'clear':
                        n['cast'] = []
                    style = dict(read_style() or {})
                    style.update(read_window())
                    if style:
                        n['style'] = style
                    voice = dict((code, var.get().strip()) for code, var in voice_vars.items() if var.get().strip())
                    if voice:
                        n['voice'] = voice
            elif t == 'choice':
                labels = [row['var'].get().strip() for row in rows]
                if not 2 <= len(labels) <= MAX_CHOICES:
                    raise ValueError(_('Нужно от 2 до {0} вариантов').format(str(MAX_CHOICES)))
                if any((not text for text in labels)):
                    raise ValueError(_('Заполните названия всех вариантов'))
                if any((len(text) > 60 for text in labels)):
                    raise ValueError(_('Название варианта длиннее 60 символов'))
                n.update(name=put_text('name', values['name'].get(), n), text=put_text('text', extra[0].get('1.0', 'end-1c'), n), options=[dict(label=keep_label(text, row), commands=row['commands']) for text, row in zip(labels, rows)])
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
                    raise ValueError(_('Сначала создайте персонажа: Ресурсы → Крупные спрайты…'))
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
                    raise ValueError(_('Сначала создайте переключатель кнопкой в редакторе события'))
                n.update(flag=flag, operation={_('Включить'): 'on', _('Выключить'): 'off', _('Переключить'): 'toggle'}[values['operation'].get()])
            elif t == 'variable':
                key = get_key(values['var'].get())
                if not key:
                    raise ValueError(_('Сначала создайте переменную: Сцена → Переменные…'))
                n.update(var=key, operation={_('Установить'): 'set', _('Прибавить'): 'add', _('Вычесть'): 'sub'}[values['operation'].get()], value=int(values['amount'].get().strip()))
            elif t in ('give_item', 'take_item'):
                key = get_key(values['item'].get())
                if not key:
                    raise ValueError(_('Сначала создайте предмет: Ресурсы → Предметы…'))
                count = int(values['count'].get().strip())
                if not 1 <= count <= 999:
                    raise ValueError(_('Количество должно быть от 1 до 999'))
                n.update(item=key, count=count)
            elif t == 'transfer':
                n.update(target=values['target'].get(), tx=int(values['tx'].get()), ty=int(values['ty'].get()), direction=int(values['direction'].get()))
                n['fade'] = values['fade'].get() == _('Затемнение')
                m = p['maps'][n['target']]
                if not (0 <= n['tx'] < m['width'] and 0 <= n['ty'] < m['height']):
                    raise ValueError(_('Точка вне карты'))
            elif t == 'sound':
                file = values['file'].get().strip()
                if not file:
                    raise ValueError(_('Выберите WAV-файл'))
                volume = int(values['volume'].get())
                if not 0 <= volume <= 100:
                    raise ValueError(_('Громкость должна быть от 0 до 100'))
                n.update(file=file, volume=volume)
            elif t in ('show_image', 'show_video'):
                file = values['file'].get().strip()
                if not file:
                    raise ValueError(_('Выберите файл'))
                duration = float(values['duration'].get())
                if not 0.05 <= duration <= 5:
                    raise ValueError(_('Длительность перехода должна быть от 0,05 до 5 секунд'))
                n.update(file=file, transition='fade' if values['transition'].get() == _('Плавно') else 'none', duration=duration, fit=next((k for k, v in FIT_NAMES.items() if v == values['fit'].get()), 'auto'))
            elif t == 'save_game':
                slot = int(values['slot'].get())
                if not 1 <= slot <= 30:
                    raise ValueError(_('Слот должен быть от 1 до 30'))
                n.update(mode='auto' if values['mode'].get() == _('Сразу в слот') else 'window', slot=slot)
            elif t in ('hide_hero', 'show_hero', 'wait', 'fade_out', 'fade_in'):
                seconds = float(values['seconds'].get().replace(',', '.'))
                if not 0 <= seconds <= 10:
                    raise ValueError(_('Длительность должна быть от 0 до 10 секунд'))
                n['seconds'] = seconds
            elif t == 'parallel':
                n['commands'] = copy.deepcopy(c.get('commands', []))
            elif t == 'interactive':
                background = values['file'].get().strip()
                if not background:
                    raise ValueError(_('Выберите фоновую картинку'))
                if not scene_state['layers']:
                    raise ValueError(_('Добавьте хотя бы один слой: кнопка «Слои и команды…»'))
                n.update(background=background, auto_close=values['auto'].get() == _('Да'), layers=copy.deepcopy(scene_state['layers']))
            elif t in ('hide_image', 'and'):
                pass
            else:
                n.update(condition=extra[0].get(), then=copy.deepcopy(c.get('then', [])), has_else=bool(else_on.get()), **{'else': copy.deepcopy(c.get('else', [])) if else_on.get() else []})
            result[0] = n
            w.destroy()
        except Exception as exc:
            messagebox.showerror(_('Команда'), str(exc), parent=w)
    ttk.Button(footer, text=_('ОК'), command=save).pack(side='left')
    ttk.Button(footer, text=_('Отмена'), command=w.destroy).pack(side='right')
    wait(a, w)
    return result[0]
