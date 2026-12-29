import uuid
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
from editor.modal import wait
from engine.resources import Resources
from support.i18n import _

MODE_STATIC = _('Статичный персонаж')
MODE_CHARACTER = _('Персонаж: 4 строки ↓ ← → ↑')
MODE_CHARACTER6 = _('Персонаж 3/4: 6 или 8 строк ↓ ← → ↑ ↘ ↗ (↙ ↖)')
MODE_OBJECT = _('Объект: кадры в одной строке')
MODE_ANIM = _('Анимация без движения (костёр, вода, свеча)')

HINTS = {
    MODE_STATIC: _('Одна картинка. Подойдёт для обычного персонажа без анимации ходьбы.'),
    MODE_CHARACTER: _('Лист персонажа: 4 строки (вниз, влево, вправо, вверх), в каждой строке свои кадры.'),
    MODE_CHARACTER6: _('Лист героя: 6 строк (вниз, влево, вправо, вверх, вниз-вправо, вверх-вправо), диагонали влево получатся зеркальным отражением. Или 8 строк: 7-я — вниз-влево, 8-я — вверх-влево, нарисованные отдельно (для несимметричных персонажей).'),
    MODE_OBJECT: _('Один PNG, состояния слева направо.\nНапример два кадра 96×112: лист 192×112, количество 2.'),
    MODE_ANIM: _('Для костра, воды, свечи.\nКартинка: все кадры в один ряд. Впишите только число кадров,\nразмер кадра программа посчитает сама.'),
}
ROW_NAMES = [('↓', _('вниз')), ('←', _('влево')), ('→', _('вправо')), ('↑', _('вверх')), ('↘', _('вниз-вправо')), ('↗', _('вверх-вправо')), ('↙', _('вниз-влево')), ('↖', _('вверх-влево'))]


def number(var, default=1):
    try:
        return max(1, int(var.get()))
    except (tk.TclError, ValueError):
        return default


def import_image(a, p):
    source = filedialog.askopenfilename(parent=a.window, title=_('Один рисунок или лист PNG'), filetypes=[(_('Изображения'), '*.png *.webp *.jpg *.jpeg *.bmp')])
    if not source:
        return
    image = Image.open(source).convert('RGBA')
    w = tk.Toplevel(a.window)
    w.title(_('Добавить графику'))
    pad = dict(padx=10, pady=4)
    mode = tk.StringVar(value=MODE_ANIM)
    name = tk.StringVar(value=_('Моя графика'))
    frames = tk.IntVar(value=4)
    fps = tk.StringVar(value='8')
    row_total = tk.IntVar(value=6)
    counts = [tk.IntVar(value=1) for _ignored in ROW_NAMES]
    every = tk.IntVar(value=8)
    auto = tk.BooleanVar(value=True)
    fw_var = tk.StringVar(value=str(image.width))
    fh_var = tk.StringVar(value=str(image.height))
    ax = tk.StringVar(value='')
    ay = tk.StringVar(value='')
    info = tk.StringVar(value='')

    ttk.Label(w, text=_('Что вы добавляете?')).grid(row=0, column=0, sticky='w', **pad)
    ttk.Combobox(w, textvariable=mode, values=[MODE_ANIM, MODE_STATIC, MODE_CHARACTER, MODE_CHARACTER6, MODE_OBJECT], state='readonly', width=46).grid(row=1, column=0, **pad)
    ttk.Label(w, text=_('Размер вашей картинки: {0} × {1} px').format(image.width, image.height)).grid(row=2, column=0, sticky='w', **pad)

    sec_name = ttk.Frame(w)
    ttk.Label(sec_name, text=_('Название'), width=22).pack(side='left')
    ttk.Entry(sec_name, textvariable=name, width=28).pack(side='left')

    sec_frames = ttk.Frame(w)
    ttk.Label(sec_frames, text=_('Сколько кадров в ряду'), width=22).pack(side='left')
    ttk.Spinbox(sec_frames, from_=1, to=512, textvariable=frames, width=6).pack(side='left')
    ttk.Label(sec_frames, text=_('   Скорость, кадр/с')).pack(side='left')
    ttk.Entry(sec_frames, textvariable=fps, width=6).pack(side='left', padx=4)

    sec_rows = ttk.Frame(w)
    ttk.Label(sec_rows, text=_('Строк в листе'), width=22).pack(side='left')
    ttk.Radiobutton(sec_rows, text=_('6 (диагонали влево — зеркалом)'), variable=row_total, value=6).pack(side='left', padx=4)
    ttk.Radiobutton(sec_rows, text='8', variable=row_total, value=8).pack(side='left', padx=4)

    sec_counts = ttk.LabelFrame(w, text=_('Кадров в каждой строке'))
    chips = []
    chip_labels = []
    for index, (arrow, word) in enumerate(ROW_NAMES):
        chip = ttk.Frame(sec_counts, padding=(6, 2))
        chip.grid(row=index // 4, column=index % 4, padx=4, pady=3)
        chip_label = ttk.Label(chip, text=arrow + ' ' + word, font=('Segoe UI', 9))
        chip_label.pack()
        chip_labels.append(chip_label)
        ttk.Spinbox(chip, from_=1, to=512, textvariable=counts[index], width=5, justify='center').pack()
        chips.append(chip)
    quick = ttk.Frame(sec_counts)
    quick.grid(row=2, column=0, columnspan=4, pady=(4, 2))
    ttk.Label(quick, text=_('Во всех строках одинаково:')).pack(side='left')
    ttk.Spinbox(quick, from_=1, to=512, textvariable=every, width=5, justify='center').pack(side='left', padx=6)

    def fill_all():
        for var in counts:
            var.set(number(every))
    ttk.Button(quick, text=_('Применить'), command=fill_all).pack(side='left')

    sec_size = ttk.Frame(w)
    ttk.Checkbutton(sec_size, text=_('Размер кадра считать автоматически (ширина и высота листа ÷ число кадров)'), variable=auto).grid(row=0, column=0, columnspan=4, sticky='w')
    ttk.Label(sec_size, text=_('Ширина кадра')).grid(row=1, column=0, sticky='w', pady=4)
    fw_entry = ttk.Entry(sec_size, textvariable=fw_var, width=8)
    fw_entry.grid(row=1, column=1, padx=6)
    ttk.Label(sec_size, text=_('Высота кадра')).grid(row=1, column=2, sticky='w', padx=(12, 0))
    fh_entry = ttk.Entry(sec_size, textvariable=fh_var, width=8)
    fh_entry.grid(row=1, column=3, padx=6)

    sec_info = ttk.Label(w, textvariable=info, wraplength=480, justify='left')

    sec_anchor = ttk.Frame(w)
    ttk.Label(sec_anchor, text=_('Опора X (пусто = центр)'), width=22).grid(row=0, column=0, sticky='w', pady=2)
    ttk.Entry(sec_anchor, textvariable=ax, width=8).grid(row=0, column=1)
    ttk.Label(sec_anchor, text=_('Опора Y (пусто = низ)'), width=22).grid(row=1, column=0, sticky='w', pady=2)
    ttk.Entry(sec_anchor, textvariable=ay, width=8).grid(row=1, column=1)

    hint = ttk.Label(w, text='', justify='left', wraplength=480)

    def layout():
        kind = mode.get()
        if kind == MODE_CHARACTER:
            return 4
        if kind == MODE_CHARACTER6:
            return row_total.get()
        return 1 if kind == MODE_OBJECT else 0

    def sheet_grid():
        kind = mode.get()
        total = layout()
        if kind in (MODE_CHARACTER, MODE_CHARACTER6):
            return max(number(v) for v in counts[:total]), total
        if kind == MODE_OBJECT:
            return number(counts[0]), 1
        return number(frames), 1

    def calc(*_ignored):
        kind = mode.get()
        if kind == MODE_STATIC:
            info.set('')
            return
        cols, rows = sheet_grid()
        fw = image.width // cols
        fh = image.height // rows
        if auto.get() and kind != MODE_ANIM:
            fw_var.set(str(fw))
            fh_var.set(str(fh))
        problems = []
        if image.width % cols:
            problems.append(_('ширина {0} px не делится на {1} поровну (остаётся {2} px)').format(image.width, cols, image.width % cols))
        if image.height % rows:
            problems.append(_('высота {0} px не делится на {1} поровну (остаётся {2} px)').format(image.height, rows, image.height % rows))
        text = _('Столбцов: {0}, рядов: {1}. Размер кадра: {2} × {3} px.').format(cols, rows, fw, fh)
        if problems:
            text += _('\nВнимание: {0}. Кадры могут сместиться — проверьте размер листа.').format('; '.join(problems))
        info.set(text)

    def update(*_ignored):
        kind = mode.get()
        total = layout()
        sections = [(sec_name, 3, True), (sec_frames, 4, kind == MODE_ANIM), (sec_rows, 5, kind == MODE_CHARACTER6), (sec_counts, 6, kind in (MODE_CHARACTER, MODE_CHARACTER6, MODE_OBJECT)), (sec_size, 7, kind in (MODE_CHARACTER, MODE_CHARACTER6, MODE_OBJECT)), (sec_info, 8, kind != MODE_STATIC), (sec_anchor, 9, kind != MODE_ANIM)]
        for section, row, visible in sections:
            section.grid(row=row, column=0, sticky='w', **pad)
            if not visible:
                section.grid_remove()
        for index, chip in enumerate(chips):
            chip_labels[index].config(text=_('Кадров') if kind == MODE_OBJECT else ROW_NAMES[index][0] + ' ' + ROW_NAMES[index][1])
            if index < total and (kind != MODE_OBJECT or index == 0):
                chip.grid()
            else:
                chip.grid_remove()
        quick.grid() if kind != MODE_OBJECT else quick.grid_remove()
        state = 'disabled' if auto.get() else 'normal'
        fw_entry.config(state=state)
        fh_entry.config(state=state)
        hint.config(text=HINTS[kind])
        calc()

    for var in (mode, row_total, auto, frames):
        var.trace_add('write', update)
    for var in counts:
        var.trace_add('write', calc)
    hint.grid(row=10, column=0, sticky='w', **pad)
    update()

    def save():
        try:
            kind = mode.get()
            static = kind == MODE_STATIC
            anim = kind == MODE_ANIM
            obj = kind in (MODE_OBJECT, MODE_ANIM)
            fps_value = 0.0
            title = name.get().strip()
            if not title:
                raise ValueError(_('Введите название'))
            if static:
                fw, fh = image.size
                result_counts = [1] * 4
                sheet = Image.new('RGBA', (fw, fh * 4))
                for row in range(4):
                    sheet.paste(image, (0, row * fh))
            elif anim:
                n = number(frames)
                if image.width % n:
                    raise ValueError(_('Ширина картинки {0} px не делится на {1} кадров поровну. Проверьте число кадров.').format(image.width, n))
                fps_value = float(fps.get().strip().replace(',', '.') or 0)
                if not 0 <= fps_value <= 60:
                    raise ValueError(_('Скорость: от 0 до 60 кадров в секунду'))
                fw = image.width // n
                fh = image.height
                result_counts = [n]
                sheet = image
            else:
                cols, rows = sheet_grid()
                fw = int(fw_var.get())
                fh = int(fh_var.get())
                result_counts = [number(counts[0])] if obj else [number(v) for v in counts[:layout()]]
                sheet = image
                if fw < 1 or fh < 1 or max(result_counts) * fw > image.width or len(result_counts) * fh > image.height:
                    raise ValueError(_('Лист не соответствует размерам или числу кадров'))
            ax_value = int(ax.get()) if ax.get().strip() and not anim else fw // 2
            ay_value = int(ay.get()) if ay.get().strip() and not anim else fh
            if not (0 <= ax_value <= fw and 0 <= ay_value <= fh):
                raise ValueError(_('Опора за пределами кадра'))
            key = 'custom_' + uuid.uuid4().hex[:12]
            folder = a.root / 'assets' / 'imported'
            folder.mkdir(exist_ok=True)
            dest = folder / (key + '.png')
            sheet.save(dest)
            spec = dict(name=title, kind='object' if obj else 'character', file=str(dest.resolve()), frame_size=[fw, fh], counts=result_counts, anchor=[ax_value, ay_value])
            if anim and fps_value > 0:
                spec['auto_fps'] = fps_value
            p['profiles'][key] = spec
            a.dirty = True
            w.destroy()
        except Exception as exc:
            a.log.exception('Import graphic')
            messagebox.showerror(_('Импорт'), str(exc), parent=w)
    buttons = ttk.Frame(w)
    buttons.grid(row=11, column=0, pady=10)
    ttk.Button(buttons, text=_('Добавить'), command=save).pack(side='left', padx=10)
    ttk.Button(buttons, text=_('Отмена'), command=w.destroy).pack(side='left', padx=10)
    wait(a, w)

def choose(a, p, current='none', direction=0, frame=0, characters_only=False):
    from editor.preview_scale import fit_scale, next_zoom, view_box, area_covers, flatten
    w = tk.Toplevel(a.window)
    w.title(_('Изображение и кадр'))
    w.geometry('%dx%d' % (min(1100, max(640, w.winfo_screenwidth() - 80)), min(760, max(480, w.winfo_screenheight() - 120))))
    result = [None]
    photos = []
    top = ttk.Frame(w, padding=8)
    top.pack(fill='x')
    left = ttk.Frame(w, padding=8)
    left.pack(side='left', fill='y')
    box = tk.Listbox(left, width=28, height=22, exportselection=False)
    box.pack(fill='both', expand=True)
    right = ttk.Frame(w, padding=8)
    right.pack(side='left', fill='both', expand=True)
    caption = ttk.Label(right, text=_('Выберите графику, затем щёлкните кадр'))
    caption.pack()
    tools = ttk.Frame(right)
    tools.pack(fill='x', pady=(4, 2))
    ttk.Button(tools, text='−', width=3, command=lambda: zoom_by(-1)).pack(side='left')
    ttk.Button(tools, text='+', width=3, command=lambda: zoom_by(1)).pack(side='left', padx=2)
    ttk.Button(tools, text=_('Вписать'), command=lambda: set_zoom(None)).pack(side='left', padx=2)
    ttk.Button(tools, text='100%', command=lambda: set_zoom(1.0)).pack(side='left', padx=2)
    zoom_label = ttk.Label(tools, text='', width=12)
    zoom_label.pack(side='left', padx=8)
    ttk.Label(tools, text=_('Ctrl + колесо — масштаб')).pack(side='right')
    holder = ttk.Frame(right)
    holder.pack(fill='both', expand=True)
    canvas = tk.Canvas(holder, bg='#30343c', width=500, height=450, highlightthickness=0)
    vbar = ttk.Scrollbar(holder, orient='vertical', command=canvas.yview)
    hbar = ttk.Scrollbar(holder, orient='horizontal', command=canvas.xview)
    canvas.configure(xscrollcommand=lambda a, b: (hbar.set(a, b), later()), yscrollcommand=lambda a, b: (vbar.set(a, b), later()))
    canvas.configure(xscrollincrement=60, yscrollincrement=60)
    vbar.pack(side='right', fill='y')
    hbar.pack(side='bottom', fill='x')
    canvas.pack(side='left', fill='both', expand=True)
    keys = []
    rects = []
    selection = [current, direction, frame]

    cache = {}
    shown = {'key': None, 'scale': None, 'job': None, 'area': None}
    zoom = {'value': None}
    pending = []

    def sheet_of(key, spec):
        if key not in cache:
            with Image.open(spec['file']) as raw:
                cache[key] = flatten(raw)
        return cache[key]

    def preload():
        import threading

        def work():
            for name, item in list(p['profiles'].items()):
                if name not in cache:
                    try:
                        with Image.open(item['file']) as raw:
                            cache.setdefault(name, flatten(raw))
                    except Exception:
                        pass
        threading.Thread(target=work, daemon=True).start()

    def set_zoom(value):
        zoom['value'] = value
        display()

    def zoom_by(direction):
        set_zoom(next_zoom(shown['scale'] or 1.0, direction))

    def wheel(event):
        if event.state & 4:
            zoom_by(1 if event.delta > 0 else -1)
        elif event.state & 1:
            canvas.xview_scroll(-1 if event.delta > 0 else 1, 'units')
        else:
            canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        return 'break'

    def draw_view():
        shown['job'] = None
        key, scale = shown['key'], shown['scale']
        if key is None or key not in cache:
            return
        sheet = cache[key]
        view_w = canvas.winfo_width() if canvas.winfo_width() > 50 else 500
        view_h = canvas.winfo_height() if canvas.winfo_height() > 50 else 450
        vx, vy = canvas.canvasx(0), canvas.canvasy(0)
        if area_covers(shown['area'], vx, vy, view_w, view_h, sheet.width * scale, sheet.height * scale):
            return
        box = view_box(max(0, vx - view_w * 0.5), max(0, vy - view_h * 0.5), view_w * 2, view_h * 2, scale, sheet.width, sheet.height)
        part = sheet.crop(box)
        size = (max(1, round(part.width * scale)), max(1, round(part.height * scale)))
        photo = ImageTk.PhotoImage(part.resize(size, Image.Resampling.NEAREST))
        photos[:] = [photo]
        canvas.delete('sheet')
        canvas.create_image(round(box[0] * scale), round(box[1] * scale), anchor='nw', image=photo, tags='sheet')
        canvas.tag_lower('sheet')
        shown['area'] = (box[0] * scale, box[1] * scale, box[2] * scale, box[3] * scale)

    def later(*_ignored):
        if shown['job'] is None:
            shown['job'] = w.after_idle(draw_view)

    def display(*_ignored):
        if not box.curselection():
            return
        key = keys[box.curselection()[0]]
        selection[0] = key
        if key == 'none':
            canvas.delete('all')
            photos.clear()
            rects.clear()
            shown.update(key=None, scale=None)
            zoom_label.config(text='')
            return
        spec = p['profiles'][key]
        if key not in cache:
            canvas.delete('all')
            canvas.create_text(20, 20, anchor='nw', text=_('Загрузка…'), fill='#ffffff')
            canvas.update_idletasks()
            shown.update(key=None, scale=None)
        sheet = sheet_of(key, spec)
        fw, fh = spec['frame_size']
        rows = spec['counts']
        room_w = canvas.winfo_width() if canvas.winfo_width() > 50 else 500
        room_h = canvas.winfo_height() if canvas.winfo_height() > 50 else 450
        if zoom['value'] is None:
            scale = fit_scale(sheet.width, sheet.height, room_w - 4, room_h - 4)
        else:
            scale = zoom['value']
        scale = round(max(0.05, scale), 3)
        zoom_label.config(text=(_('Авто ') if zoom['value'] is None else '') + str(round(scale * 100)) + '%')
        if shown['key'] != key or shown['scale'] != scale:
            same = shown['key'] == key
            fx, fy = canvas.xview()[0], canvas.yview()[0]
            canvas.delete('all')
            photos.clear()
            canvas.configure(scrollregion=(0, 0, max(1, round(sheet.width * scale)), max(1, round(sheet.height * scale))))
            shown.update(key=key, scale=scale, area=None)
            canvas.xview_moveto(fx if same else 0)
            canvas.yview_moveto(fy if same else 0)
        else:
            canvas.delete('frame')
        rects.clear()
        diagonal = False
        for row, count in enumerate(rows):
            for col in range(count):
                bounds = (col * fw * scale, row * fh * scale, (col + 1) * fw * scale, (row + 1) * fh * scale)
                if row >= 4:
                    diagonal = True
                    canvas.create_rectangle(*bounds, outline='#55606e', dash=(3, 3), width=1, tags='frame')
                    continue
                rects.append((bounds, row, col))
                chosen = row == selection[1] and col == selection[2]
                canvas.create_rectangle(*bounds, outline='#ffd35e' if chosen else '#7f96ae', width=3 if chosen else 1, tags='frame')
        note = _(' (серые строки — диагонали героя, их выбирать не нужно)') if diagonal else ''
        caption.config(text=_('{0} — щёлкните нужный кадр{1}').format(spec['name'], note))
        draw_view()

    def resized(event):
        if pending:
            w.after_cancel(pending.pop())
        pending.append(w.after(150, display))

    def refresh():
        keys.clear()
        box.delete(0, 'end')
        if not characters_only:
            keys.append('none')
            box.insert('end', _('Без изображения'))
        for key, spec in p['profiles'].items():
            if not characters_only or spec['kind'] == 'character':
                keys.append(key)
                box.insert('end', spec['name'])
        index = keys.index(selection[0]) if selection[0] in keys else 0
        box.selection_set(index)
        display()

    def click(e):
        cx, cy = canvas.canvasx(e.x), canvas.canvasy(e.y)
        for bounds, row, col in rects:
            if bounds[0] <= cx < bounds[2] and bounds[1] <= cy < bounds[3]:
                selection[1] = row if p['profiles'][selection[0]]['kind'] == 'character' else 0
                selection[2] = col
                display()
                break

    def add():
        import_image(a, p)
        refresh()
        w.grab_set()

    def save():
        key = selection[0]
        if key != 'none':
            spec = p['profiles'][key]
            selection[1] = min(selection[1], len(spec['counts']) - 1, 3)
            selection[2] = min(selection[2], spec['counts'][selection[1]] - 1)
        result[0] = tuple(selection)
        w.destroy()
    ttk.Button(top, text=_('Добавить свою графику…'), command=add).pack(side='left')
    ttk.Button(top, text=_('Выбрать'), command=save).pack(side='right')
    ttk.Button(top, text=_('Отмена'), command=w.destroy).pack(side='right', padx=8)
    box.bind('<<ListboxSelect>>', display)
    canvas.bind('<Button-1>', click)
    canvas.bind('<Configure>', resized)
    canvas.bind('<MouseWheel>', wheel)
    w.after(30, refresh)
    w.after(300, preload)
    wait(a, w)
    return result[0]
