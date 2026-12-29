import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog, colorchooser
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageTk
from engine.dialogue_style import resolve as dialogue_style
from engine.text import path as font_path
from engine.portraits import check, count_uses, render, source, SPRITE_FILTERS, DIM_DEFAULT, COLOR
from editor.scroll_panel import fit_dialog
from support.i18n import _

STAGE = (640, 360)
MODES = (('none', _('Обычный')), ('gray', _('Чёрно-белый')), ('sepia', _('Сепия')))
FILES = [(_('Картинки'), '*.png *.jpg *.jpeg *.webp *.bmp *.gif'), (_('Все файлы'), '*.*')]


def next_id(taken, prefix):
    number = 1
    while prefix + str(number) in taken:
        number += 1
    return prefix + str(number)


def free_name(name, taken):
    base = name.strip() or _('Спрайт')
    lowered = {t.lower() for t in taken}
    result = base
    number = 2
    while result.lower() in lowered:
        result = base + ' ' + str(number)
        number += 1
    return result


def show(a):
    p = a.project
    chars = p.setdefault('portraits', {})
    w = tk.Toplevel(a.window)
    w.title(_('Крупные спрайты'))
    fit_dialog(w, 1220, 831)
    state = dict(photo=None, loading=False, drag=None)
    try:
        font = ImageFont.truetype(font_path(a.root, p), 12)
    except Exception:
        font = None
    char_ids = []
    pose_ids = []
    dim0 = dict(DIM_DEFAULT)
    dim0.update(p.get('portrait_dim') or {})
    v = dict(scale=tk.DoubleVar(value=80), flip=tk.BooleanVar(value=False), cl=tk.DoubleVar(value=0), ct=tk.DoubleVar(value=0), cr=tk.DoubleVar(value=0), cb=tk.DoubleVar(value=0), brightness=tk.DoubleVar(value=100), contrast=tk.DoubleVar(value=100), saturation=tk.DoubleVar(value=100), opacity=tk.DoubleVar(value=100), tint=tk.StringVar(value='#ffffff'), tint_strength=tk.DoubleVar(value=0), mode=tk.StringVar(value='none'), dim_b=tk.DoubleVar(value=round(dim0['brightness'] * 100)), dim_s=tk.DoubleVar(value=round(dim0['saturation'] * 100)), dim_z=tk.DoubleVar(value=round(dim0['scale'] * 100)), preview_dim=tk.BooleanVar(value=False))
    cols = ttk.Frame(w)
    cols.pack(side='left', fill='y', padx=(12, 14), pady=12)
    cols.columnconfigure(1, minsize=28)
    cols.rowconfigure(1, weight=1)
    right = ttk.Frame(w)
    right.pack(side='left', fill='both', expand=True, padx=(14, 12), pady=12)
    ttk.Label(cols, text=_('Персонажи')).grid(row=0, column=0, sticky='w', pady=(0, 4))
    char_list = tk.Listbox(cols, width=24, height=20, exportselection=False)
    char_list.grid(row=1, column=0, sticky='nsew')
    ttk.Label(cols, text=_('Спрайты персонажа (★ — основной)')).grid(row=0, column=2, sticky='w', pady=(0, 4))
    pose_list = tk.Listbox(cols, width=30, height=20, exportselection=False)
    pose_list.grid(row=1, column=2, sticky='nsew')
    canvas = tk.Canvas(right, width=STAGE[0], height=STAGE[1], highlightthickness=1, highlightbackground='#888')
    canvas.pack(anchor='nw')
    image_id = canvas.create_image(0, 0, anchor='nw')
    info = ttk.Label(right, text=_('Тяните спрайт мышью, колесо мыши меняет размер.'))
    info.pack(anchor='w', pady=(4, 6))
    tabs = ttk.Notebook(right)
    tabs.pack(fill='x')
    place_tab = ttk.Frame(tabs, padding=8)
    crop_tab = ttk.Frame(tabs, padding=8)
    filter_tab = ttk.Frame(tabs, padding=8)
    dim_tab = ttk.Frame(tabs, padding=8)
    tabs.add(place_tab, text=_('Размещение'))
    tabs.add(crop_tab, text=_('Обрезка'))
    tabs.add(filter_tab, text=_('Фильтры'))
    tabs.add(dim_tab, text=_('Говорящий'))

    def changed():
        try:
            check(chars, p.get('portrait_dim'))
        except ValueError as exc:
            messagebox.showerror(_('Крупные спрайты'), str(exc), parent=w)
            return False
        a.dirty = True
        a.invalidate()
        return True

    def current_char():
        sel = char_list.curselection()
        return char_ids[sel[0]] if sel else None

    def current_pose_id():
        sel = pose_list.curselection()
        return pose_ids[sel[0]] if sel else None

    def current_pose():
        cid = current_char()
        pid = current_pose_id()
        if cid is None or pid is None:
            return None
        return next((s for s in chars[cid]['poses'] if s['id'] == pid), None)

    def refresh_preview():
        bg = Image.new('RGB', STAGE, (44, 48, 58))
        d = ImageDraw.Draw(bg)
        pose = current_pose()
        message = ''
        if pose:
            shade = dict(p.get('portrait_dim') or DIM_DEFAULT) if v['preview_dim'].get() else None
            placed = render(source(pose), STAGE, shade)
            if placed:
                pic, x, y = placed
                bg.paste(pic, (x, y), pic)
                info.configure(text=_('Положение: по горизонтали {0}%, низ спрайта {1}% высоты. Тяните мышью, колесо меняет размер.').format(str(round(pose.get('x', 0.5) * 100)), str(round(pose.get('y', 1.0) * 100))))
            else:
                message = _('Файл спрайта не открывается')
        else:
            message = _('Выберите или добавьте спрайт')
        style = dialogue_style(p)
        k = STAGE[1] / 540
        margin = round(style['margin'] * k)
        box_h = round(style['height'] * k)
        if style['position'] == 'top':
            top = margin
        elif style['position'] == 'center':
            top = (STAGE[1] - box_h) // 2
        else:
            top = STAGE[1] - margin - box_h
        d.rectangle((margin, top, STAGE[0] - margin, top + box_h), outline=(193, 207, 230))
        d.text((margin + 8, top + 6), _('Окно сообщения'), fill=(193, 207, 230), font=font)
        if message:
            d.text((20, 20), message, fill=(255, 220, 160), font=font)
        state['photo'] = ImageTk.PhotoImage(bg)
        canvas.itemconfigure(image_id, image=state['photo'])

    def load_pose():
        pose = current_pose()
        state['loading'] = True
        try:
            if pose:
                s = source(pose)
                f = s['filters']
                l, t, r, b = s['crop']
                v['scale'].set(round(s['scale'] * 100))
                v['flip'].set(s['flip'])
                v['cl'].set(round(l * 100))
                v['ct'].set(round(t * 100))
                v['cr'].set(round((1 - r) * 100))
                v['cb'].set(round((1 - b) * 100))
                v['brightness'].set(round(f['brightness'] * 100))
                v['contrast'].set(round(f['contrast'] * 100))
                v['saturation'].set(round(f['saturation'] * 100))
                v['opacity'].set(round(f['opacity'] * 100))
                v['tint'].set(f['tint'])
                v['tint_strength'].set(round(f['tint_strength'] * 100))
                v['mode'].set(f['mode'])
        finally:
            state['loading'] = False
        refresh_preview()

    def on_change(*_ignored):
        if state['loading']:
            return
        pose = current_pose()
        if pose is None:
            return
        pose['scale'] = max(0.1, min(2.0, round(v['scale'].get()) / 100))
        pose['flip'] = bool(v['flip'].get())
        l = round(v['cl'].get()) / 100
        t = round(v['ct'].get()) / 100
        r = 1 - round(v['cr'].get()) / 100
        b = 1 - round(v['cb'].get()) / 100
        if r - l >= 0.05 and b - t >= 0.05:
            pose['crop'] = [round(l, 3), round(t, 3), round(r, 3), round(b, 3)]
        tint = v['tint'].get().strip()
        if not COLOR.match(tint):
            tint = (pose.get('filters') or {}).get('tint', '#ffffff')
        pose['filters'] = dict(brightness=round(v['brightness'].get()) / 100, contrast=round(v['contrast'].get()) / 100, saturation=round(v['saturation'].get()) / 100, opacity=round(v['opacity'].get()) / 100, tint=tint, tint_strength=round(v['tint_strength'].get()) / 100, mode=v['mode'].get())
        if changed():
            refresh_preview()

    def on_dim(*_ignored):
        if state['loading']:
            return
        p['portrait_dim'] = dict(brightness=round(round(v['dim_b'].get()) / 100, 2), saturation=round(round(v['dim_s'].get()) / 100, 2), scale=round(round(v['dim_z'].get()) / 100, 2))
        if changed():
            refresh_preview()

    def slider(tab, row, text, var, low, high, command=on_change):
        ttk.Label(tab, text=text).grid(row=row, column=0, sticky='w', padx=(0, 8), pady=2)
        value = ttk.Label(tab, width=5, anchor='e')

        def show_value(*_ignored):
            value.configure(text=str(round(var.get())))
        var.trace_add('write', show_value)
        show_value()
        scale = ttk.Scale(tab, from_=low, to=high, orient='horizontal', variable=var, length=320, command=lambda _value: command())
        scale.grid(row=row, column=1, sticky='we')
        value.grid(row=row, column=2, padx=6)
        tab.columnconfigure(1, weight=1)
        return scale

    def refresh_chars(select=None):
        char_list.delete(0, 'end')
        char_ids[:] = list(chars)
        for cid in char_ids:
            char_list.insert('end', chars[cid]['name'] + '  (' + str(len(chars[cid]['poses'])) + ')')
        if select in char_ids:
            char_list.selection_set(char_ids.index(select))
        elif char_ids:
            char_list.selection_set(0)
        refresh_poses()

    def refresh_poses(select=None):
        pose_list.delete(0, 'end')
        pose_ids[:] = []
        cid = current_char()
        if cid:
            for i, s in enumerate(chars[cid]['poses']):
                pose_ids.append(s['id'])
                pose_list.insert('end', ('★ ' if i == 0 else '   ') + s['name'])
        if select in pose_ids:
            pose_list.selection_set(pose_ids.index(select))
        elif pose_ids:
            pose_list.selection_set(0)
        load_pose()

    def add_char():
        name = simpledialog.askstring(_('Персонаж'), _('Имя персонажа:'), parent=w)
        if not name or not name.strip():
            return
        if name.strip().lower() in {c['name'].lower() for c in chars.values()}:
            messagebox.showinfo(_('Персонаж'), _('Такой персонаж уже есть.'), parent=w)
            return
        cid = next_id(chars, 'c')
        chars[cid] = dict(name=name.strip(), poses=[])
        if changed():
            refresh_chars(cid)

    def rename_char():
        cid = current_char()
        if cid is None:
            return
        name = simpledialog.askstring(_('Персонаж'), _('Новое имя:'), initialvalue=chars[cid]['name'], parent=w)
        if not name or not name.strip():
            return
        if name.strip().lower() in {c['name'].lower() for k, c in chars.items() if k != cid}:
            messagebox.showinfo(_('Персонаж'), _('Такой персонаж уже есть.'), parent=w)
            return
        chars[cid]['name'] = name.strip()
        if changed():
            refresh_chars(cid)

    def delete_char():
        cid = current_char()
        if cid is None:
            return
        used = count_uses(p, cid)
        if used:
            messagebox.showinfo(_('Персонаж'), _('Персонаж используется в командах событий: {0}. Сначала уберите эти команды.').format(str(used)), parent=w)
            return
        if messagebox.askyesno(_('Персонаж'), _('Удалить «{0}» со всеми спрайтами?').format(chars[cid]['name']), parent=w):
            del chars[cid]
            if changed():
                refresh_chars()

    def add_poses():
        cid = current_char()
        if cid is None:
            messagebox.showinfo(_('Спрайты'), _('Сначала создайте или выберите персонажа.'), parent=w)
            return
        names = filedialog.askopenfilenames(parent=w, title=_('Крупные спрайты'), filetypes=FILES)
        if not names:
            return
        poses = chars[cid]['poses']
        last = None
        for name in names:
            base = poses[0] if poses else None
            pose = dict(id=next_id([s['id'] for s in poses], 's'), name=free_name(Path(name).stem, [s['name'] for s in poses]), file=str(Path(name).resolve()), x=base.get('x', 0.5) if base else 0.5, y=base.get('y', 1.0) if base else 1.0, scale=base.get('scale', 0.8) if base else 0.8, flip=False, crop=[0.0, 0.0, 1.0, 1.0], filters=dict(SPRITE_FILTERS))
            poses.append(pose)
            last = pose['id']
        if changed():
            refresh_chars(cid)
            refresh_poses(last)

    def rename_pose():
        pose = current_pose()
        cid = current_char()
        if pose is None:
            return
        name = simpledialog.askstring(_('Спрайт'), _('Новое название:'), initialvalue=pose['name'], parent=w)
        if not name or not name.strip():
            return
        if name.strip().lower() in {s['name'].lower() for s in chars[cid]['poses'] if s is not pose}:
            messagebox.showinfo(_('Спрайт'), _('Спрайт с таким названием уже есть у персонажа.'), parent=w)
            return
        pose['name'] = name.strip()
        if changed():
            refresh_poses(pose['id'])

    def delete_pose():
        pose = current_pose()
        cid = current_char()
        if pose is None:
            return
        used = count_uses(p, cid, pose['id'])
        text = _('Удалить спрайт «{0}»?').format(pose['name'])
        if used:
            text += _(' Он выбран в командах событий ({0}), там будет показан основной спрайт персонажа.').format(str(used))
        if messagebox.askyesno(_('Спрайт'), text, parent=w):
            chars[cid]['poses'] = [s for s in chars[cid]['poses'] if s is not pose]
            if changed():
                refresh_chars(cid)

    def make_main():
        pose = current_pose()
        cid = current_char()
        if pose is None:
            return
        poses = chars[cid]['poses']
        poses.remove(pose)
        poses.insert(0, pose)
        if changed():
            refresh_poses(pose['id'])

    def set_position(x=None, y=None):
        pose = current_pose()
        if pose is None:
            return
        if x is not None:
            pose['x'] = x
        if y is not None:
            pose['y'] = y
        if changed():
            refresh_preview()

    def reset_crop():
        for key in ('cl', 'ct', 'cr', 'cb'):
            v[key].set(0)
        on_change()

    def reset_filters():
        for key, value in (('brightness', 100), ('contrast', 100), ('saturation', 100), ('opacity', 100), ('tint_strength', 0)):
            v[key].set(value)
        v['tint'].set('#ffffff')
        v['mode'].set('none')
        on_change()

    def choose_tint():
        color = colorchooser.askcolor(color=v['tint'].get(), parent=w)
        if color and color[1]:
            v['tint'].set(color[1])
            on_change()

    def press(e):
        pose = current_pose()
        if pose is None:
            return
        state['drag'] = (pose.get('x', 0.5) * STAGE[0] - e.x, pose.get('y', 1.0) * STAGE[1] - e.y)

    def drag(e):
        pose = current_pose()
        if pose is None or state['drag'] is None:
            return
        pose['x'] = round(max(-0.5, min(1.5, (e.x + state['drag'][0]) / STAGE[0])), 3)
        pose['y'] = round(max(0.0, min(1.5, (e.y + state['drag'][1]) / STAGE[1])), 3)
        a.dirty = True
        refresh_preview()

    def release(e):
        if state['drag'] is not None:
            state['drag'] = None
            changed()

    def wheel(e):
        if current_pose() is None:
            return
        v['scale'].set(max(10, min(200, round(v['scale'].get()) + (3 if e.delta > 0 else -3))))
        on_change()
    canvas.bind('<ButtonPress-1>', press)
    canvas.bind('<B1-Motion>', drag)
    canvas.bind('<ButtonRelease-1>', release)
    canvas.bind('<MouseWheel>', wheel)
    char_list.bind('<<ListboxSelect>>', lambda e: refresh_poses())
    pose_list.bind('<<ListboxSelect>>', lambda e: load_pose())
    for number, (text, command) in enumerate(((_('Добавить'), add_char), (_('Переименовать'), rename_char), (_('Удалить'), delete_char))):
        ttk.Button(cols, text=text, command=command).grid(row=2 + number, column=0, sticky='ew', pady=3)
    for number, (text, command) in enumerate(((_('Добавить файлы…'), add_poses), (_('Переименовать'), rename_pose), (_('Сделать основным'), make_main), (_('Удалить'), delete_pose))):
        ttk.Button(cols, text=text, command=command).grid(row=2 + number, column=2, sticky='ew', pady=3)
    slider(place_tab, 0, _('Размер (% высоты экрана)'), v['scale'], 10, 200)
    ttk.Checkbutton(place_tab, text=_('Отзеркалить'), variable=v['flip'], command=on_change).grid(row=1, column=1, sticky='w')
    row = ttk.Frame(place_tab)
    row.grid(row=2, column=0, columnspan=3, sticky='we', pady=6)
    for column in range(4):
        row.columnconfigure(column, weight=1, uniform='place')
    for column, (text, x) in enumerate(((_('Слева'), 0.25), (_('По центру'), 0.5), (_('Справа'), 0.75))):
        ttk.Button(row, text=text, command=lambda x=x: set_position(x=x)).grid(row=0, column=column, sticky='ew', padx=2, pady=2)
    ttk.Button(row, text=_('Низ экрана'), command=lambda: set_position(y=1.0)).grid(row=0, column=3, sticky='ew', padx=2, pady=2)
    for i, (key, text) in enumerate((('cl', _('Обрезать слева, %')), ('ct', _('Обрезать сверху, %')), ('cr', _('Обрезать справа, %')), ('cb', _('Обрезать снизу, %')))):
        slider(crop_tab, i, text, v[key], 0, 90)
    ttk.Button(crop_tab, text=_('Сбросить обрезку'), command=reset_crop).grid(row=4, column=0, columnspan=3, sticky='ew', pady=6)
    slider(filter_tab, 0, _('Яркость, %'), v['brightness'], 0, 200)
    slider(filter_tab, 1, _('Контраст, %'), v['contrast'], 0, 200)
    slider(filter_tab, 2, _('Насыщенность, %'), v['saturation'], 0, 200)
    slider(filter_tab, 3, _('Непрозрачность, %'), v['opacity'], 0, 100)
    slider(filter_tab, 4, _('Сила цветового оттенка, %'), v['tint_strength'], 0, 100)
    tint_row = ttk.Frame(filter_tab)
    tint_row.grid(row=5, column=1, sticky='w')
    ttk.Label(filter_tab, text=_('Цвет оттенка')).grid(row=5, column=0, sticky='w')
    entry = ttk.Entry(tint_row, textvariable=v['tint'], width=10)
    entry.pack(side='left')
    entry.bind('<FocusOut>', on_change)
    entry.bind('<Return>', on_change)
    ttk.Button(tint_row, text=_('Выбрать…'), command=choose_tint).pack(side='left', padx=6)
    mode_row = ttk.Frame(filter_tab)
    mode_row.grid(row=6, column=1, sticky='w', pady=4)
    ttk.Label(filter_tab, text=_('Режим')).grid(row=6, column=0, sticky='w')
    for key, text in MODES:
        ttk.Radiobutton(mode_row, text=text, value=key, variable=v['mode'], command=on_change).pack(side='left', padx=4)
    ttk.Button(filter_tab, text=_('Сбросить фильтры'), command=reset_filters).grid(row=7, column=0, columnspan=3, sticky='ew', pady=6)
    ttk.Label(dim_tab, text=_('Так выглядят персонажи, которые сейчас не говорят (общая настройка проекта).'), wraplength=520).grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 6))
    slider(dim_tab, 1, _('Яркость, %'), v['dim_b'], 0, 200, on_dim)
    slider(dim_tab, 2, _('Насыщенность, %'), v['dim_s'], 0, 200, on_dim)
    slider(dim_tab, 3, _('Размер, % от обычного'), v['dim_z'], 50, 100, on_dim)
    ttk.Checkbutton(dim_tab, text=_('Показать выбранный спрайт как не говорящий'), variable=v['preview_dim'], command=refresh_preview).grid(row=4, column=0, columnspan=3, sticky='w', pady=6)
    refresh_chars()
    return w
