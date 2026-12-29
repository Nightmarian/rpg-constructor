import copy
import math
import uuid
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, simpledialog
from PIL import Image, ImageTk
from editor.modal import wait
from editor.object_tools import definitions, current, remove, title, reorder, mark, z_of
from editor.scroll_panel import ScrollPanel, fit_dialog
from support.i18n import _

LAYERS = [('below', _('Под героем')), ('normal', _('Как герой (по высоте Y)')), ('above', _('Над героем'))]
SHORT = {'below': _('под героем'), 'normal': _('как герой'), 'above': _('над героем')}
RANK = {'below': 0, 'normal': 1, 'above': 2}
BLENDS = [('normal', _('Обычное')), ('multiply', _('Умножение (тени, затемнение)')), ('screen', _('Экран (свет, осветление)')), ('add', _('Сложение (яркое свечение)'))]
MAX_PIXELS = 36000000
MAX_ZONES = 32
CW = 620
CH = 620

def object_profiles(p):
    return [(k, s) for k, s in p['profiles'].items() if s['kind'] == 'object']

def add_toolbar(a):
    a.object_def = None
    a.selected_object = None
    a.drag_object = None
    a.drag_offset = (0, 0)
    a.object_keys = []
    a.object_snap = tk.BooleanVar(value=False)
    a.object_var = tk.StringVar()
    bar = ttk.Frame(a.window, padding=4)
    bar.pack(fill='x')
    ttk.Radiobutton(bar, text=_('Объект'), variable=a.tool, value='object').pack(side='left', padx=5)
    a.object_box = ttk.Combobox(bar, textvariable=a.object_var, state='readonly', width=28)
    a.object_box.pack(side='left', padx=5)
    a.object_box.bind('<<ComboboxSelected>>', lambda e: choose_def(a))
    ttk.Button(bar, text=_('Библиотека объектов…'), command=lambda: manage(a)).pack(side='left', padx=5)
    ttk.Checkbutton(bar, text=_('Привязка к клеткам'), variable=a.object_snap).pack(side='left', padx=8)
    ttk.Button(bar, text=_('Свойства…'), command=lambda: properties(a)).pack(side='left', padx=5)
    ttk.Label(bar, text=_('Щелчок — поставить или выбрать, тянуть — переместить, правая кнопка — удалить')).pack(side='left', padx=8)

def refresh_toolbar(a):
    defs = definitions(a.project)
    if a.object_def not in defs:
        a.object_def = next(iter(defs), None)
    a.object_keys = list(defs)
    a.object_box['values'] = [defs[k].get('name') or k for k in a.object_keys]
    if a.object_def is None:
        a.object_var.set('')
    else:
        a.object_var.set(defs[a.object_def].get('name') or a.object_def)

def choose_def(a):
    index = a.object_box.current()
    if 0 <= index < len(a.object_keys):
        a.object_def = a.object_keys[index]
        a.tool.set('object')

def add_picture(a, parent):
    source = filedialog.askopenfilename(parent=parent, title=_('Картинка объекта'), filetypes=[(_('Изображения'), '*.png *.webp *.jpg *.jpeg *.bmp')])
    if not source:
        return None
    image = Image.open(source).convert('RGBA')
    w, h = image.size
    if w * h > MAX_PIXELS:
        messagebox.showerror(_('Картинка'), _('Слишком большая картинка (больше 36 мегапикселей). Уменьшите её.'), parent=parent)
        return None
    name = simpledialog.askstring(_('Название'), _('Название объекта:'), initialvalue=Path(source).stem, parent=parent)
    if not name or not name.strip():
        return None
    key = 'custom_' + uuid.uuid4().hex[:12]
    folder = a.root / 'assets' / 'imported'
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (key + '.png')
    image.save(dest)
    a.project['profiles'][key] = dict(name=name.strip(), kind='object', file=str(dest.resolve()), frame_size=[w, h], counts=[1], anchor=[w // 2, h])
    a.dirty = True
    return key

def manage(a):
    if a.playing or a.job:
        return
    p = a.project
    defs = definitions(p)
    w = tk.Toplevel(a.window)
    w.title(_('Библиотека объектов'))
    fit_dialog(w, 1500, 900)
    keys = []
    gfx_keys = []
    state = {'loading': False}
    photos = []
    geo = {}
    drag = {}
    footer = ttk.Frame(w, padding=8)
    footer.pack(side='bottom', fill='x')
    left = ttk.Frame(w, padding=8)
    left.pack(side='left', fill='y')
    buttons = ttk.Frame(left)
    buttons.pack(side='bottom', fill='x', pady=6)
    box = tk.Listbox(left, width=32, height=12, exportselection=False)
    box.pack(fill='both', expand=True)
    scroll = ScrollPanel(w)
    scroll.pack(side='left', fill='both', expand=True)
    form = scroll.content
    v_name = tk.StringVar()
    v_gfx = tk.StringVar()
    v_frame = tk.StringVar(value='0')
    v_layer = tk.StringVar()
    v_blend = tk.StringVar()
    v_sort = tk.StringVar(value='0')
    v_opacity = tk.DoubleVar(value=100.0)
    percent = tk.StringVar(value='100 %')
    ttk.Label(form, text=_('Название')).grid(row=0, column=0, sticky='w', pady=4)
    ttk.Entry(form, textvariable=v_name, width=36).grid(row=0, column=1, sticky='w', pady=4)
    ttk.Label(form, text=_('Графика')).grid(row=1, column=0, sticky='w', pady=4)
    gfx_box = ttk.Combobox(form, textvariable=v_gfx, state='readonly', width=34)
    gfx_box.grid(row=1, column=1, sticky='w', pady=4)
    ttk.Label(form, text=_('Кадр (с нуля)')).grid(row=2, column=0, sticky='w', pady=4)
    ttk.Spinbox(form, from_=0, to=99, textvariable=v_frame, width=6).grid(row=2, column=1, sticky='w', pady=4)
    ttk.Label(form, text=_('Слой')).grid(row=3, column=0, sticky='w', pady=4)
    layer_box = ttk.Combobox(form, textvariable=v_layer, values=[t for _ignored, t in LAYERS], state='readonly', width=34)
    layer_box.grid(row=3, column=1, sticky='w', pady=4)
    ttk.Label(form, text=_('Наложение')).grid(row=4, column=0, sticky='w', pady=4)
    blend_box = ttk.Combobox(form, textvariable=v_blend, values=[t for _ignored, t in BLENDS], state='readonly', width=34)
    blend_box.grid(row=4, column=1, sticky='w', pady=4)
    ttk.Label(form, text=_('Прозрачность')).grid(row=5, column=0, sticky='w', pady=4)
    opacity_row = ttk.Frame(form)
    opacity_row.grid(row=5, column=1, sticky='w', pady=4)
    ttk.Scale(opacity_row, from_=0, to=100, variable=v_opacity, length=240, command=lambda value: apply()).pack(side='left')
    ttk.Label(opacity_row, textvariable=percent, width=7).pack(side='left', padx=6)
    ttk.Label(form, text=_('Смещение порядка (px)')).grid(row=6, column=0, sticky='w', pady=4)
    ttk.Spinbox(form, from_=-5000, to=5000, increment=8, textvariable=v_sort, width=8).grid(row=6, column=1, sticky='w', pady=4)
    ttk.Label(form, wraplength=520, justify='left', text=_('«Как герой»: герой проходит перед объектом, когда стоит ниже его основания, и за ним, когда выше. Смещение сдвигает эту границу: больше — объект чаще закрывает героя. Порядок объектов друг над другом задают кнопки «Выше» и «Ниже» под списком: верхний в списке рисуется поверх нижних, независимо от слоя. Слой («Под героем» / «Как герой» / «Над героем») определяет только положение относительно героя и NPC.')).grid(row=7, column=0, columnspan=3, sticky='w', pady=4)
    ttk.Label(form, wraplength=520, justify='left', text=_('Столкновение: тяните мышью по картинке, чтобы нарисовать красный прямоугольник — сюда герой и NPC не зайдут. Правая кнопка — удалить прямоугольник. Жёлтый крест — точка опоры (ноги). Без прямоугольников объект проходимый. В редакторе включите «Проверять препятствия», чтобы проверить.')).grid(row=8, column=0, columnspan=3, sticky='w', pady=4)
    canvas = tk.Canvas(form, width=CW, height=CH, bg='#303643', highlightthickness=0)
    canvas.grid(row=0, column=3, rowspan=11, padx=14, pady=4, sticky='n')

    def selected():
        picked = box.curselection()
        return keys[picked[0]] if picked else None

    def caption(key):
        od = defs[key]
        return _('{0}  [{1}, слой {2}]').format(od.get('name') or key, SHORT.get(od.get('layer', 'normal'), ''), str(z_of(od)))

    def preview():
        canvas.delete('all')
        geo.clear()
        key = selected()
        if key is None:
            return
        od = defs[key]
        spec = p['profiles'].get(od.get('profile'))
        if spec is None:
            return
        fw, fh = spec['frame_size']
        scale = spec.get('scale', 1.0)
        frame = max(0, min(spec['counts'][0] - 1, od.get('frame', 0)))
        with Image.open(spec['file']) as sheet:
            image = sheet.crop((frame * fw, 0, (frame + 1) * fw, fh)).convert('RGBA')
        zoom = min(8, CW * 0.6 / (fw * scale), CH * 0.6 / (fh * scale))
        image = image.resize((max(1, round(fw * scale * zoom)), max(1, round(fh * scale * zoom))), Image.Resampling.NEAREST)
        photos[:] = [ImageTk.PhotoImage(image)]
        ox = (CW - image.width) // 2
        oy = (CH - image.height) // 2
        canvas.create_image(ox, oy, anchor='nw', image=photos[0])
        canvas.create_rectangle(ox, oy, ox + image.width, oy + image.height, outline='#6b7a90', dash=(4, 4))
        ax = spec['anchor'][0] * scale
        ay = spec['anchor'][1] * scale
        geo.update(ox=ox, oy=oy, z=zoom, ax=ax, ay=ay, scale=scale, fw=fw, fh=fh)
        for zx, zy, zw, zh in od.get('zones', []):
            canvas.create_rectangle(ox + (ax + zx) * zoom, oy + (ay + zy) * zoom, ox + (ax + zx + zw) * zoom, oy + (ay + zy + zh) * zoom, outline='#ff3070', fill='#ff3070', stipple='gray50', width=3)
        px = ox + ax * zoom
        py = oy + ay * zoom
        canvas.create_line(px - 9, py, px + 9, py, fill='#ffffff', width=4)
        canvas.create_line(px, py - 9, px, py + 9, fill='#ffffff', width=4)
        canvas.create_line(px - 8, py, px + 8, py, fill='#ff2f6a', width=2)
        canvas.create_line(px, py - 8, px, py + 8, fill='#ff2f6a', width=2)

    def zone_press(e):
        if selected() is None or not geo:
            return
        drag['start'] = (e.x, e.y)
        drag['item'] = canvas.create_rectangle(e.x, e.y, e.x, e.y, outline='#39ff14', width=4)

    def zone_move(e):
        if 'item' in drag:
            canvas.coords(drag['item'], drag['start'][0], drag['start'][1], e.x, e.y)

    def zone_release(e):
        start = drag.pop('start', None)
        drag.pop('item', None)
        key = selected()
        if start is None or key is None or not geo:
            return
        x0, x1 = sorted((start[0], e.x))
        y0, y1 = sorted((start[1], e.y))
        if x1 - x0 >= 4 and y1 - y0 >= 4:
            z = geo['z']
            zones = defs[key].setdefault('zones', [])
            if len(zones) < MAX_ZONES:
                zones.append([round((x0 - geo['ox']) / z - geo['ax'], 1), round((y0 - geo['oy']) / z - geo['ay'], 1), round((x1 - x0) / z, 1), round((y1 - y0) / z, 1)])
                a.dirty = True
        preview()

    def zone_delete(e):
        key = selected()
        if key is None or not geo:
            return
        z = geo['z']
        zones = defs[key].get('zones', [])
        for zone in reversed(zones):
            x0 = geo['ox'] + (geo['ax'] + zone[0]) * z
            y0 = geo['oy'] + (geo['ay'] + zone[1]) * z
            if x0 <= e.x <= x0 + zone[2] * z and y0 <= e.y <= y0 + zone[3] * z:
                zones.remove(zone)
                a.dirty = True
                break
        preview()

    def zone_auto():
        key = selected()
        if key is None or not geo:
            return
        width = geo['fw'] * geo['scale']
        height = geo['fh'] * geo['scale']
        defs[key]['zones'] = [[round(width * 0.2 - geo['ax'], 1), round(height * 0.8 - geo['ay'], 1), round(width * 0.6, 1), round(height * 0.2, 1)]]
        a.dirty = True
        preview()

    def zone_clear():
        key = selected()
        if key is None:
            return
        defs[key]['zones'] = []
        a.dirty = True
        preview()

    def load(*_ignored):
        key = selected()
        state['loading'] = True
        try:
            gfx_keys[:] = [k for k, s in object_profiles(p)]
            gfx_box['values'] = [s['name'] for k, s in object_profiles(p)]
            if key is None:
                for var in (v_name, v_gfx, v_layer, v_blend):
                    var.set('')
                v_frame.set('0')
                v_sort.set('0')
                v_opacity.set(100.0)
            else:
                od = defs[key]
                v_name.set(od.get('name', ''))
                if od.get('profile') in gfx_keys:
                    gfx_box.current(gfx_keys.index(od['profile']))
                else:
                    v_gfx.set('')
                v_frame.set(str(od.get('frame', 0)))
                v_layer.set(dict(LAYERS).get(od.get('layer', 'normal'), ''))
                v_blend.set(dict(BLENDS).get(od.get('blend', 'normal'), ''))
                v_opacity.set(round(od.get('opacity', 1.0) * 100))
                v_sort.set(str(od.get('sort_offset', 0)))
            percent.set(str(round(v_opacity.get())) + ' %')
        finally:
            state['loading'] = False
        preview()

    def apply(*_ignored):
        key = selected()
        if state['loading'] or key is None:
            return
        od = defs[key]
        od['name'] = v_name.get().strip()
        index = gfx_box.current()
        if 0 <= index < len(gfx_keys):
            od['profile'] = gfx_keys[index]
        spec = p['profiles'][od['profile']]
        try:
            frame = int(v_frame.get())
        except ValueError:
            frame = od.get('frame', 0)
        od['frame'] = max(0, min(spec['counts'][0] - 1, frame))
        index = layer_box.current()
        if index >= 0:
            od['layer'] = LAYERS[index][0]
        index = blend_box.current()
        if index >= 0:
            od['blend'] = BLENDS[index][0]
        od['opacity'] = round(max(0.0, min(100.0, v_opacity.get())) / 100, 2)
        try:
            od['sort_offset'] = max(-5000, min(5000, int(v_sort.get())))
        except ValueError:
            pass
        percent.set(str(round(od['opacity'] * 100)) + ' %')
        a.dirty = True
        position = keys.index(key)
        box.delete(position)
        box.insert(position, caption(key))
        box.selection_set(position)
        preview()

    def fill_list(choose=None):
        keys[:] = sorted(defs, key=lambda k: -z_of(defs[k]))
        box.delete(0, 'end')
        for key in keys:
            box.insert('end', caption(key))
        if choose in keys:
            box.selection_set(keys.index(choose))
        elif keys:
            box.selection_set(0)
        load()

    def shift(direction):
        key = selected()
        if key is None:
            return
        pos = keys.index(key)
        other = pos - direction
        if not 0 <= other < len(keys):
            messagebox.showinfo(_('Порядок'), _('Этот объект уже {0} в списке.').format(_('самый верхний') if direction > 0 else _('самый нижний')), parent=w)
            return
        order = list(keys)
        order[pos], order[other] = order[other], order[pos]
        for index, k in enumerate(order):
            defs[k]['z'] = len(order) - 1 - index
        a.dirty = True
        fill_list(key)
        a.invalidate()

    def reset_order():
        if not messagebox.askyesno(_('Порядок'), _('Сбросить порядок? Объекты снова будут упорядочены по слою («Под героем» / «Как герой» / «Над героем») и по высоте Y.'), parent=w):
            return
        for od in defs.values():
            od.pop('z', None)
        a.dirty = True
        fill_list(selected())
        a.invalidate()

    def new_from_picture():
        graphic = add_picture(a, w)
        if graphic is None:
            return
        key = 'obj_' + uuid.uuid4().hex[:8]
        top = max((z_of(d) for d in defs.values()), default=-1) + 1
        defs[key] = dict(name=p['profiles'][graphic]['name'], profile=graphic, layer='normal', blend='normal', opacity=1.0, sort_offset=0, frame=0, zones=[], z=min(1000, top))
        a.dirty = True
        fill_list(key)

    def duplicate():
        key = selected()
        if key is None:
            return
        new = 'obj_' + uuid.uuid4().hex[:8]
        defs[new] = copy.deepcopy(defs[key])
        defs[new]['name'] = _('{0} (копия)').format(defs[key].get('name') or key)
        a.dirty = True
        fill_list(new)

    def delete():
        key = selected()
        if key is None:
            return
        used = sum((1 for m in p['maps'].values() for o in m.get('objects', []) if o['def'] == key))
        text = _('Удалить «{0}»?').format(defs[key].get('name') or key)
        if used:
            text += _('\nЕго экземпляры на картах ({0}) тоже будут удалены.').format(str(used))
        if not messagebox.askyesno(_('Удаление'), text, parent=w):
            return
        for m in p['maps'].values():
            m['objects'] = [o for o in m.get('objects', []) if o['def'] != key]
        del defs[key]
        if a.object_def == key:
            a.object_def = None
        a.selected_object = None
        a.dirty = True
        fill_list()

    def resize():
        key = selected()
        if key is None:
            return
        from editor.graphics_ui import edit
        edit(a, p, defs[key]['profile'])
        a.dirty = True
        preview()

    def place():
        key = selected()
        if key is None:
            return
        apply()
        a.object_def = key
        a.tool.set('object')
        w.destroy()

    ttk.Button(buttons, text=_('▲ Выше (поверх остальных)'), command=lambda: shift(1)).pack(fill='x', pady=2)
    ttk.Button(buttons, text=_('▼ Ниже (под остальными)'), command=lambda: shift(-1)).pack(fill='x', pady=2)
    ttk.Button(buttons, text=_('Сбросить порядок (по Y)'), command=reset_order).pack(fill='x', pady=2)
    ttk.Button(buttons, text=_('Новый из картинки…'), command=new_from_picture).pack(fill='x', pady=2)
    ttk.Button(buttons, text=_('Копия'), command=duplicate).pack(fill='x', pady=2)
    ttk.Button(buttons, text=_('Удалить'), command=delete).pack(fill='x', pady=2)
    ttk.Button(form, text=_('Размер и опора…'), command=resize).grid(row=1, column=2, padx=6)
    zone_bar = ttk.Frame(form)
    zone_bar.grid(row=10, column=0, columnspan=3, pady=2)
    ttk.Button(zone_bar, text=_('Основание автоматически'), command=zone_auto).pack(side='left', padx=6)
    ttk.Button(zone_bar, text=_('Очистить столкновения'), command=zone_clear).pack(side='left', padx=6)
    ttk.Button(footer, text=_('Закрыть'), command=w.destroy).pack(side='right', padx=6)
    ttk.Button(footer, text=_('Поставить на карту'), command=place).pack(side='right', padx=6)
    box.bind('<<ListboxSelect>>', load)
    canvas.bind('<Button-1>', zone_press)
    canvas.bind('<B1-Motion>', zone_move)
    canvas.bind('<ButtonRelease-1>', zone_release)
    canvas.bind('<Button-3>', zone_delete)
    v_name.trace_add('write', apply)
    v_frame.trace_add('write', apply)
    v_sort.trace_add('write', apply)
    for combo in (gfx_box, layer_box, blend_box):
        combo.bind('<<ComboboxSelected>>', apply)
    fill_list(a.object_def if a.object_def in defs else None)
    wait(a, w)
    a.reload_scene()
    refresh_toolbar(a)

def properties(a, o=None):
    o = o or current(a)
    if o is None:
        messagebox.showinfo(_('Объект'), _('Сначала выберите объект щелчком инструментом «Объект».'), parent=a.window)
        return
    defs = definitions(a.project)
    keys = list(defs)
    w = tk.Toplevel(a.window)
    w.title(_('Свойства объекта'))
    v_x = tk.StringVar(value=str(o['x']))
    v_y = tk.StringVar(value=str(o['y']))
    ttk.Label(w, text=_('Объект')).grid(row=0, column=0, sticky='w', padx=10, pady=6)
    kind = ttk.Combobox(w, values=[defs[k].get('name') or k for k in keys], state='readonly', width=32)
    kind.grid(row=0, column=1, padx=10, pady=6)
    kind.current(keys.index(o['def']))
    ttk.Label(w, text=_('X (пиксели карты)')).grid(row=1, column=0, sticky='w', padx=10, pady=6)
    ttk.Entry(w, textvariable=v_x, width=16).grid(row=1, column=1, sticky='w', padx=10, pady=6)
    ttk.Label(w, text=_('Y (опора объекта, ноги)')).grid(row=2, column=0, sticky='w', padx=10, pady=6)
    ttk.Entry(w, textvariable=v_y, width=16).grid(row=2, column=1, sticky='w', padx=10, pady=6)

    def save():
        try:
            x = float(v_x.get().replace(',', '.'))
            y = float(v_y.get().replace(',', '.'))
            if not (math.isfinite(x) and math.isfinite(y) and abs(x) <= 10000000 and abs(y) <= 10000000):
                raise ValueError('range')
        except ValueError:
            messagebox.showerror(_('Объект'), _('Координаты должны быть числами.'), parent=w)
            return
        o['def'] = keys[kind.current()]
        o['x'] = x
        o['y'] = y
        a.dirty = True
        w.destroy()

    def delete():
        remove(a, o)
        a.dirty = True
        w.destroy()
    footer = ttk.Frame(w)
    footer.grid(row=3, column=0, columnspan=2, pady=10)
    ttk.Button(footer, text=_('Применить'), command=save).pack(side='left', padx=6)
    ttk.Button(footer, text=_('Удалить объект'), command=delete).pack(side='left', padx=6)
    ttk.Button(footer, text=_('Закрыть'), command=w.destroy).pack(side='left', padx=6)
    wait(a, w)

def delete_selected(a):
    o = current(a)
    if o is None:
        messagebox.showinfo(_('Удаление'), _('Выберите объект щелчком инструментом «Объект».'), parent=a.window)
        return
    if messagebox.askyesno(_('Удалить'), _('Удалить объект «{0}»?').format(title(a, o)), parent=a.window):
        remove(a, o)
        a.dirty = True
        a.invalidate()

def reorder_selected(a, mode):
    o = current(a)
    if o is None:
        messagebox.showinfo(_('Порядок'), _('Сначала выберите объект щелчком инструментом «Объект».'), parent=a.window)
        return
    defs = definitions(a.project)
    order = sorted(defs, key=lambda k: -z_of(defs[k]))
    key = o['def']
    pos = order.index(key)
    target = {'up': pos - 1, 'down': pos + 1, 'top': 0, 'bottom': len(order) - 1}.get(mode)
    if target is None or target == pos or not 0 <= target < len(order):
        a.status.set(_('«{0}» уже {1} в списке библиотеки.').format(title(a, o), _('самый верхний') if mode in ('up', 'top') else _('самый нижний')))
        return
    order.insert(target, order.pop(pos))
    for index, k in enumerate(order):
        defs[k]['z'] = len(order) - 1 - index
    mark(a)
    a.status.set(_('Порядок изменён: «{0}» теперь {1}-й сверху из {2} (так же в библиотеке объектов).').format(title(a, o), str(target + 1), str(len(order))))
