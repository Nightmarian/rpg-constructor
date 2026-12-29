import copy
import shutil
import uuid
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, simpledialog
from PIL import Image, ImageTk
from engine.layers import ensure, new_layer
from support.i18n import _

BLEND_NAMES = [('normal', _('Обычное')), ('multiply', _('Умножение (тени)')), ('screen', _('Экран (свет)')), ('add', _('Сложение (свечение)'))]
REPEATS = [('none', _('Не повторять')), ('x', _('По горизонтали')), ('y', _('По вертикали')), ('both', _('В обе стороны'))]
FIELDS = [('name', _('Название')), ('scroll_x', _('Движение по X (px/с)')), ('scroll_y', _('Движение по Y (px/с)')), ('offset_x', _('Сдвиг X (px карты)')), ('offset_y', _('Сдвиг Y (px карты)')), ('scale', _('Масштаб')), ('frames', _('Кадров в ряду')), ('fps', _('Скорость анимации (кадров/с)'))]

def add_toolbar(a):
    from editor.toolbar_tabs import page
    bar = page(a, _('Слои'))
    ttk.Button(bar, text=_('Слои карты…'), command=lambda: show(a)).pack(side='left', padx=5)
    ttk.Label(bar, text=_('Небо, облака, туман и другие картинки позади или поверх героя.')).pack(side='left', padx=8)

def changed(a):
    a.dirty = True
    a.invalidate()

def show(a):
    if a.playing or a.job:
        return
    old = getattr(a, 'layers_window', None)
    if old is not None and old.winfo_exists():
        old.lift()
        return
    w = tk.Toplevel(a.window)
    w.geometry('1280x760')
    w.minsize(1020, 620)
    a.layers_window = w
    state = {'map': None, 'photo': None, 'scale': 1.0, 'origin': (0, 0), 'drag': None, 'job': None}
    vars = {key: tk.StringVar() for key, _ignored in FIELDS}
    vars['parallax'] = tk.StringVar(value='0.9')
    v_follow = tk.BooleanVar(value=True)
    v_opacity = tk.DoubleVar(value=100.0)
    v_blend = tk.StringVar()
    v_repeat = tk.StringVar()
    v_file = tk.StringVar()

    left = ttk.Frame(w, padding=8)
    left.pack(side='left', fill='y')
    buttons = ttk.Frame(left)
    buttons.pack(side='bottom', fill='x', pady=(6, 0))
    box = tk.Listbox(left, width=32, height=8, exportselection=False)
    box.pack(side='top', fill='both', expand=True)

    right = ttk.Frame(w, padding=8)
    right.pack(side='left', fill='y')

    view = ttk.Frame(w, padding=8)
    view.pack(side='left', fill='both', expand=True)
    ttk.Label(view, text=_('Предпросмотр карты. Выберите слой в списке и тяните его мышью. Стрелки — на 1 px, Shift + стрелки — на 10 px.'), wraplength=520, justify='left').pack(side='top', anchor='w', pady=(0, 6))
    preview = tk.Canvas(view, bg='#161a22', highlightthickness=1, highlightbackground='#444', takefocus=1)
    preview.pack(side='top', fill='both', expand=True)

    def layers():
        return ensure(a.world.map)

    def rows():
        return list(reversed(layers()))

    def selected():
        picked = box.curselection()
        if not picked:
            return None
        items = rows()
        return items[picked[0]] if picked[0] < len(items) else None

    def caption(layer):
        mark = '[x] ' if layer.get('visible', True) else '[ ] '
        if layer['kind'] == 'actors':
            return _('▶ Герой и объекты')
        if layer['kind'] == 'background':
            return _('{0}Фон карты').format(mark)
        return mark + layer.get('name', _('Слой'))

    def schedule():
        if state['job'] is None and w.winfo_exists():
            state['job'] = w.after(30, render)

    def render():
        state['job'] = None
        if not w.winfo_exists():
            return
        cw = max(2, preview.winfo_width() - 2)
        ch = max(2, preview.winfo_height() - 2)
        try:
            mid = a.world.map_id
            bw, bh = a.scene.size(a.project, mid)
            factor = min(cw / bw, ch / bh)
            pw = max(2, int(bw * factor))
            ph = max(2, int(bh * factor))
            frame = a.scene.draw(a.project, a.world.view_state(), (pw, ph), origin=(0, 0), view=(bw, bh), editor=True)
            photo = ImageTk.PhotoImage(frame)
        except Exception:
            a.log.exception('Layer preview')
            return
        ox = (cw - pw) // 2 + 1
        oy = (ch - ph) // 2 + 1
        state.update(photo=photo, scale=factor, origin=(ox, oy))
        preview.delete('all')
        preview.create_image(ox, oy, anchor='nw', image=photo)
        layer = selected()
        if layer is not None and layer['kind'] == 'image':
            data = a.scene.layer_frames(layer)
            if data and data[0]:
                tile = data[0][0]
                scale = max(0.01, float(layer.get('scale', 1.0)))
                x0 = ox + float(layer.get('offset_x', 0.0)) * factor
                y0 = oy + float(layer.get('offset_y', 0.0)) * factor
                preview.create_rectangle(x0, y0, x0 + tile.width * scale * factor, y0 + tile.height * scale * factor, outline='#33c8ff', dash=(5, 3), width=2)

    def sync_follow(*_ignored):
        layer = selected()
        if layer is None or layer['kind'] != 'image':
            return
        if v_follow.get():
            parallax_entry.configure(state='disabled')
            return
        parallax_entry.configure(state='normal')
        try:
            if float(vars['parallax'].get().replace(',', '.')) >= 0.999:
                vars['parallax'].set('0.9')
        except ValueError:
            vars['parallax'].set('0.9')

    def refresh(choose=None):
        state['map'] = a.world.map_id
        w.title(_('Слои карты — {0}').format(a.world.map_id))
        items = rows()
        box.delete(0, 'end')
        for layer in items:
            box.insert('end', caption(layer))
        if choose is not None and choose in items:
            box.selection_set(items.index(choose))
        elif items:
            box.selection_set(0)
        load()

    def load(*_ignored):
        layer = selected()
        is_image = layer is not None and layer['kind'] == 'image'
        for widget in form_widgets:
            try:
                widget.configure(state=('readonly' if isinstance(widget, ttk.Combobox) else 'normal') if is_image else 'disabled')
            except tk.TclError:
                pass
        schedule()
        if not is_image:
            info.config(text=_('Служебная строка. Её можно двигать вверх и вниз: всё выше неё рисуется над героем, всё ниже — под ним.') if layer is not None and layer['kind'] == 'actors' else _('Фон карты. Его можно скрыть и двигать, чтобы поставить небо позади него. Для неба фон должен быть PNG с прозрачными местами.'))
            return
        info.config(text='')
        for key, _ignored in FIELDS:
            vars[key].set(str(layer.get(key, '')))
        value = float(layer.get('parallax', 1.0))
        v_follow.set(value >= 0.999)
        vars['parallax'].set(str(value if value < 0.999 else 0.9))
        sync_follow()
        v_opacity.set(round(layer.get('opacity', 1.0) * 100))
        v_blend.set(dict(BLEND_NAMES).get(layer.get('blend', 'normal'), ''))
        v_repeat.set(dict(REPEATS).get(layer.get('repeat', 'none'), ''))
        v_file.set(Path(layer.get('file', '')).name)

    def apply():
        layer = selected()
        if layer is None or layer['kind'] != 'image':
            return
        try:
            layer['name'] = vars['name'].get().strip() or _('Слой')
            for key in ('scroll_x', 'scroll_y', 'offset_x', 'offset_y', 'scale', 'fps'):
                layer[key] = float(vars[key].get().replace(',', '.'))
            frames = int(vars['frames'].get())
            if frames < 1 or layer['scale'] <= 0 or layer['fps'] <= 0:
                raise ValueError('range')
            layer['frames'] = frames
            if v_follow.get():
                layer['parallax'] = 1.0
            else:
                depth = float(vars['parallax'].get().replace(',', '.'))
                if depth < 0 or depth > 1:
                    raise ValueError('depth')
                layer['parallax'] = depth
        except ValueError:
            messagebox.showerror(_('Слой'), _('Проверьте числа: масштаб, скорость и кадры должны быть больше нуля, а глубина — от 0 до 1.'), parent=w)
            return
        layer['opacity'] = round(max(0.0, min(100.0, v_opacity.get())) / 100, 2)
        blend = [k for k, t in BLEND_NAMES if t == v_blend.get()]
        repeat = [k for k, t in REPEATS if t == v_repeat.get()]
        layer['blend'] = blend[0] if blend else 'normal'
        layer['repeat'] = repeat[0] if repeat else 'none'
        changed(a)
        refresh(layer)

    def fit_map():
        layer = selected()
        if layer is None or layer['kind'] != 'image':
            return
        apply()
        data = a.scene.layer_frames(layer)
        if not data or not data[0]:
            return
        tile = data[0][0]
        bw, bh = a.scene.size(a.project, a.world.map_id)
        layer['scale'] = round(max(bw / tile.width, bh / tile.height), 3)
        layer['offset_x'] = 0.0
        layer['offset_y'] = 0.0
        layer['parallax'] = 1.0
        layer['repeat'] = 'none'
        changed(a)
        refresh(layer)

    def add():
        source = filedialog.askopenfilename(parent=w, title=_('Картинка слоя'), filetypes=[(_('Изображения'), '*.png *.webp *.gif *.jpg *.jpeg *.bmp')])
        if not source:
            return
        try:
            image = Image.open(source)
            animated = getattr(image, 'is_animated', False)
            frames = 1
            if not animated:
                frames = simpledialog.askinteger(_('Кадры'), _('Сколько кадров в одной строке картинки?\n1 — обычная картинка (небо, туман).'), initialvalue=1, minvalue=1, maxvalue=200, parent=w)
                if frames is None:
                    return
                if image.width % frames:
                    raise ValueError(_('Ширина картинки {0} px не делится на {1} кадров поровну.').format(str(image.width), str(frames)))
            folder = a.root / 'assets' / 'imported'
            folder.mkdir(parents=True, exist_ok=True)
            dest = folder / ('layer_' + uuid.uuid4().hex[:12] + Path(source).suffix.lower())
            shutil.copyfile(source, dest)
        except Exception as exc:
            messagebox.showerror(_('Слой'), str(exc), parent=w)
            return
        layer = new_layer(str(dest.resolve()), Path(source).stem, frames)
        items = layers()
        index = next((i for i, l in enumerate(items) if l['kind'] == 'background'), -1) + 1
        items.insert(index, layer)
        changed(a)
        refresh(layer)

    def replace_file():
        layer = selected()
        if layer is None or layer['kind'] != 'image':
            return
        source = filedialog.askopenfilename(parent=w, title=_('Новая картинка слоя'), filetypes=[(_('Изображения'), '*.png *.webp *.gif *.jpg *.jpeg *.bmp')])
        if not source:
            return
        folder = a.root / 'assets' / 'imported'
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / ('layer_' + uuid.uuid4().hex[:12] + Path(source).suffix.lower())
        shutil.copyfile(source, dest)
        layer['file'] = str(dest.resolve())
        changed(a)
        refresh(layer)

    def duplicate():
        layer = selected()
        if layer is None or layer['kind'] != 'image':
            return
        items = layers()
        copy_ = copy.deepcopy(layer)
        copy_['id'] = 'layer_' + uuid.uuid4().hex[:8]
        copy_['name'] = _('{0} (копия)').format(layer.get('name', _('Слой')))
        items.insert(items.index(layer) + 1, copy_)
        changed(a)
        refresh(copy_)

    def delete():
        layer = selected()
        if layer is None or layer['kind'] != 'image':
            return
        if not messagebox.askyesno(_('Удалить слой'), _('Удалить слой «{0}»? Файл картинки останется на диске.').format(layer.get('name', '')), parent=w):
            return
        layers().remove(layer)
        changed(a)
        refresh()

    def move(delta):
        layer = selected()
        if layer is None:
            return
        items = layers()
        i = items.index(layer)
        j = i + delta
        if 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            changed(a)
            refresh(layer)

    def toggle():
        layer = selected()
        if layer is None or layer['kind'] == 'actors':
            return
        layer['visible'] = not layer.get('visible', True)
        changed(a)
        refresh(layer)

    def shift_layer(layer, dx, dy):
        layer['offset_x'] = round(float(layer.get('offset_x', 0.0)) + dx, 1)
        layer['offset_y'] = round(float(layer.get('offset_y', 0.0)) + dy, 1)
        vars['offset_x'].set(str(layer['offset_x']))
        vars['offset_y'].set(str(layer['offset_y']))
        a.dirty = True
        schedule()

    def press(e):
        preview.focus_set()
        layer = selected()
        if layer is None or layer['kind'] != 'image':
            state['drag'] = None
            return
        state['drag'] = (e.x, e.y, float(layer.get('offset_x', 0.0)), float(layer.get('offset_y', 0.0)), layer)

    def drag(e):
        item = state['drag']
        if item is None:
            return
        x0, y0, ox, oy, layer = item
        factor = max(state['scale'], 0.001)
        layer['offset_x'] = round(ox + (e.x - x0) / factor, 1)
        layer['offset_y'] = round(oy + (e.y - y0) / factor, 1)
        vars['offset_x'].set(str(layer['offset_x']))
        vars['offset_y'].set(str(layer['offset_y']))
        a.dirty = True
        schedule()

    def release(e):
        if state['drag'] is not None:
            state['drag'] = None
            changed(a)

    def key(e):
        layer = selected()
        if layer is None or layer['kind'] != 'image':
            return
        step = 10 if e.state & 1 else 1
        delta = {'Left': (-step, 0), 'Right': (step, 0), 'Up': (0, -step), 'Down': (0, step)}.get(e.keysym)
        if delta is None:
            return
        shift_layer(layer, *delta)
        changed(a)
        return 'break'

    for text, fn in ((_('Добавить картинку…'), add), (_('Копия'), duplicate), (_('Удалить'), delete), (_('Вверх (ближе к зрителю)'), lambda: move(1)), (_('Вниз (дальше)'), lambda: move(-1)), (_('Показать / скрыть'), toggle)):
        ttk.Button(buttons, text=text, command=fn).pack(fill='x', pady=2)

    form_widgets = []
    info = ttk.Label(right, text='', wraplength=360, justify='left')
    info.grid(row=0, column=0, columnspan=2, sticky='w', pady=4)
    row = 1
    for key_name, title in FIELDS:
        ttk.Label(right, text=title).grid(row=row, column=0, sticky='w', pady=3)
        entry = ttk.Entry(right, textvariable=vars[key_name], width=16)
        entry.grid(row=row, column=1, sticky='w', pady=3, padx=(8, 0))
        form_widgets.append(entry)
        row += 1
        if key_name == 'name':
            follow = ttk.Checkbutton(right, text=_('Двигается вместе с картой'), variable=v_follow, command=sync_follow)
            follow.grid(row=row, column=0, columnspan=2, sticky='w', pady=3)
            form_widgets.append(follow)
            row += 1
            ttk.Label(right, text=_('Глубина (0 = на экране, 0.9 = далеко)')).grid(row=row, column=0, sticky='w', pady=3)
            parallax_entry = ttk.Entry(right, textvariable=vars['parallax'], width=16)
            parallax_entry.grid(row=row, column=1, sticky='w', pady=3, padx=(8, 0))
            row += 1
    ttk.Label(right, text=_('Прозрачность, %')).grid(row=row, column=0, sticky='w', pady=3)
    scale = ttk.Scale(right, from_=0, to=100, variable=v_opacity, length=160)
    scale.grid(row=row, column=1, sticky='w', pady=3, padx=(8, 0))
    form_widgets.append(scale)
    row += 1
    ttk.Label(right, text=_('Наложение')).grid(row=row, column=0, sticky='w', pady=3)
    blend_box = ttk.Combobox(right, textvariable=v_blend, values=[t for _ignored, t in BLEND_NAMES], state='readonly', width=18)
    blend_box.grid(row=row, column=1, sticky='w', pady=3, padx=(8, 0))
    form_widgets.append(blend_box)
    row += 1
    ttk.Label(right, text=_('Повторять картинку')).grid(row=row, column=0, sticky='w', pady=3)
    repeat_box = ttk.Combobox(right, textvariable=v_repeat, values=[t for _ignored, t in REPEATS], state='readonly', width=18)
    repeat_box.grid(row=row, column=1, sticky='w', pady=3, padx=(8, 0))
    form_widgets.append(repeat_box)
    row += 1
    ttk.Label(right, text=_('Файл')).grid(row=row, column=0, sticky='w', pady=3)
    ttk.Label(right, textvariable=v_file, wraplength=150).grid(row=row, column=1, sticky='w', pady=3, padx=(8, 0))
    row += 1
    replace = ttk.Button(right, text=_('Заменить картинку…'), command=replace_file)
    replace.grid(row=row, column=1, sticky='w', pady=3, padx=(8, 0))
    form_widgets.append(replace)
    row += 1
    fit_button = ttk.Button(right, text=_('Растянуть на всю карту'), command=fit_map)
    fit_button.grid(row=row, column=1, sticky='w', pady=3, padx=(8, 0))
    form_widgets.append(fit_button)
    row += 1
    apply_button = ttk.Button(right, text=_('Применить'), command=apply)
    apply_button.grid(row=row, column=1, sticky='w', pady=8, padx=(8, 0))
    form_widgets.append(apply_button)
    row += 1
    ttk.Label(right, wraplength=360, justify='left', text=_('Слои выше строки «Герой и объекты» рисуются над героем, ниже — под ним. Чтобы небо было видно сквозь фон, фон карты должен быть PNG с прозрачными местами, а слой неба стоять под фоном. Если галочка «Двигается вместе с картой» снята, слой смещается медленнее карты (глубина меньше 1).')).grid(row=row, column=0, columnspan=2, sticky='w', pady=8)

    box.bind('<<ListboxSelect>>', load)
    preview.bind('<Button-1>', press)
    preview.bind('<B1-Motion>', drag)
    preview.bind('<ButtonRelease-1>', release)
    preview.bind('<KeyPress>', key)
    preview.bind('<Configure>', lambda e: schedule())

    def watch():
        if not w.winfo_exists():
            return
        if state['map'] != a.world.map_id:
            refresh()
        w.after(500, watch)

    def close():
        a.layers_window = None
        w.destroy()
    w.protocol('WM_DELETE_WINDOW', close)
    refresh()
    watch()
