import copy
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
from editor.modal import wait
from editor.scroll_panel import fit_dialog
from editor.conditions import Condition
from editor.command_tree import CommandTree
from engine import hotspots
from support.i18n import _

CANVAS_W = 640
CANVAS_H = 400
HIGHLIGHTS = {'outline': _('Контур'), 'bright': _('Осветление'), 'both': _('Контур и осветление'), 'none': _('Без выделения')}


def new_layer(path, bg):
    img = hotspots.load(path)
    if img is None:
        raise ValueError(_('Не удалось открыть картинку: {0}').format(path))
    return dict(name=os.path.splitext(os.path.basename(path))[0], file=path,
                x=max(0, (bg.width - img.width) // 2), y=max(0, (bg.height - img.height) // 2),
                scale=1.0, highlight='outline', once=False, condition={}, commands=[])


def edit_layers(a, p, background, layers, parent=None):
    owner = parent or a.window
    bg = hotspots.load(background)
    if bg is None:
        messagebox.showinfo(_('Слои'), _('Сначала выберите фоновую картинку.'), parent=owner)
        return None
    layers = copy.deepcopy(layers)
    result = [None]
    w = tk.Toplevel(owner)
    w.title(_('Слои интерактивной картинки'))
    fit_dialog(w, 1280, 900)
    footer = ttk.Frame(w, padding=8)
    footer.pack(side='bottom', fill='x')
    left = ttk.Frame(w, padding=8)
    left.pack(side='left', fill='y')
    right = ttk.Frame(w, padding=8)
    right.pack(side='left', fill='both', expand=True)

    f = min(CANVAS_W / bg.width, CANVAS_H / bg.height)
    bw, bh = max(1, round(bg.width * f)), max(1, round(bg.height * f))
    ox, oy = (CANVAS_W - bw) // 2, (CANVAS_H - bh) // 2
    bg_photo = ImageTk.PhotoImage(bg.convert('RGB').resize((bw, bh), Image.Resampling.LANCZOS))
    photos = {}
    sel = [None]
    cond = [None]
    loading = [False]
    drag = [None]

    canvas = tk.Canvas(left, width=CANVAS_W, height=CANVAS_H, bg='#222222', highlightthickness=0)
    canvas.pack()
    ttk.Label(left, text=_('Перетаскивайте предметы мышью. Нижний в списке лежит сверху.'), wraplength=CANVAS_W).pack(anchor='w', pady=4)
    list_frame = ttk.Frame(left)
    list_frame.pack(fill='x')
    listbox = tk.Listbox(list_frame, height=5, exportselection=False)
    listbox.pack(side='left', fill='x', expand=True)
    list_bar = ttk.Scrollbar(list_frame, orient='vertical', command=listbox.yview)
    list_bar.pack(side='right', fill='y')
    listbox.configure(yscrollcommand=list_bar.set)
    buttons = ttk.Frame(left)
    buttons.pack(fill='x', pady=6)

    form = ttk.Frame(right)
    form.pack(fill='x')
    name_var = tk.StringVar()
    scale_var = tk.StringVar()
    x_var = tk.StringVar()
    y_var = tk.StringVar()
    hl_var = tk.StringVar()
    once_var = tk.BooleanVar()
    for row, (text, var) in enumerate(((_('Название'), name_var), (_('Масштаб (1 = как файл)'), scale_var), (_('X на фоне, px'), x_var), (_('Y на фоне, px'), y_var))):
        ttk.Label(form, text=text).grid(row=row, column=0, sticky='w', pady=3)
        ttk.Entry(form, textvariable=var, width=30).grid(row=row, column=1, sticky='w', pady=3)
    ttk.Label(form, text=_('Выделение при наведении')).grid(row=4, column=0, sticky='w', pady=3)
    ttk.Combobox(form, textvariable=hl_var, values=list(HIGHLIGHTS.values()), state='readonly', width=28).grid(row=4, column=1, sticky='w', pady=3)
    ttk.Checkbutton(form, text=_('Скрыть после клика (запоминается в сохранении)'), variable=once_var).grid(row=5, column=0, columnspan=2, sticky='w', pady=3)
    ttk.Label(right, text=_('Показывать слой, только если:')).pack(anchor='w', pady=(8, 0))
    cond_holder = ttk.Frame(right)
    cond_holder.pack(fill='x')
    ttk.Label(right, text=_('Команды при клике на слой:')).pack(anchor='w', pady=(8, 0))
    tree = CommandTree(right, a, p)
    tree.frame.pack(fill='both', expand=True)

    def label_of(layer):
        return layer.get('name') or os.path.basename(layer['file'])

    def refresh_list(select=None):
        listbox.delete(0, 'end')
        for i, layer in enumerate(layers):
            listbox.insert('end', str(i + 1) + '. ' + label_of(layer))
        if select is not None and 0 <= select < len(layers):
            listbox.selection_set(select)
            listbox.see(select)

    def redraw():
        canvas.delete('all')
        canvas.create_image(ox, oy, anchor='nw', image=bg_photo)
        if len(photos) > 200:
            photos.clear()
        for i, layer in enumerate(layers):
            img = hotspots.load(layer.get('file'))
            if img is None:
                continue
            x, y, sw, sh = hotspots.layer_box(layer, img, f, ox, oy)
            key = (layer['file'], sw, sh)
            if key not in photos:
                photos[key] = ImageTk.PhotoImage(img.resize((sw, sh), Image.Resampling.LANCZOS))
            canvas.create_image(x, y, anchor='nw', image=photos[key])
            if i == sel[0]:
                canvas.create_rectangle(x, y, x + sw, y + sh, outline='#ffdd33', width=2)

    def flush():
        if sel[0] is None or not 0 <= sel[0] < len(layers):
            return
        if cond[0] is not None:
            layers[sel[0]]['condition'] = cond[0].get()

    def store(*_ignored):
        if loading[0] or sel[0] is None:
            return
        layer = layers[sel[0]]
        layer['name'] = name_var.get().strip()
        try:
            layer['scale'] = max(0.05, min(20.0, float(scale_var.get().replace(',', '.'))))
        except ValueError:
            pass
        for key, var in (('x', x_var), ('y', y_var)):
            try:
                layer[key] = int(float(var.get().replace(',', '.')))
            except ValueError:
                pass
        layer['highlight'] = next((k for k, v in HIGHLIGHTS.items() if v == hl_var.get()), 'outline')
        layer['once'] = bool(once_var.get())
        listbox.delete(sel[0])
        listbox.insert(sel[0], str(sel[0] + 1) + '. ' + label_of(layer))
        listbox.selection_set(sel[0])
        redraw()

    def load_fields():
        loading[0] = True
        if cond[0] is not None:
            cond[0].frame.destroy()
            cond[0] = None
        if sel[0] is None:
            for var in (name_var, scale_var, x_var, y_var, hl_var):
                var.set('')
            once_var.set(False)
            tree.set([])
        else:
            layer = layers[sel[0]]
            name_var.set(layer.get('name', ''))
            scale_var.set(str(layer.get('scale', 1.0)))
            x_var.set(str(layer.get('x', 0)))
            y_var.set(str(layer.get('y', 0)))
            hl_var.set(HIGHLIGHTS.get(layer.get('highlight', 'outline'), HIGHLIGHTS['outline']))
            once_var.set(bool(layer.get('once', False)))
            cond[0] = Condition(cond_holder, p, layer.get('condition', {}))
            cond[0].frame.pack(fill='x')
            layer.setdefault('commands', [])
            tree.set(layer['commands'])
        loading[0] = False

    def choose(index):
        flush()
        sel[0] = index
        load_fields()
        refresh_list(index)
        redraw()

    def on_select(_event=None):
        current = listbox.curselection()
        flush()
        sel[0] = current[0] if current else None
        load_fields()
        redraw()

    def press(event):
        index = hotspots.pick(layers, range(len(layers)), (event.x, event.y), f, ox, oy)
        if index is None:
            return
        choose(index)
        drag[0] = (event.x, event.y, layers[index].get('x', 0), layers[index].get('y', 0))

    def motion(event):
        if drag[0] is None or sel[0] is None:
            return
        sx, sy, lx, ly = drag[0]
        layer = layers[sel[0]]
        layer['x'] = int(lx + (event.x - sx) / f)
        layer['y'] = int(ly + (event.y - sy) / f)
        loading[0] = True
        x_var.set(str(layer['x']))
        y_var.set(str(layer['y']))
        loading[0] = False
        redraw()

    def release(_event):
        drag[0] = None

    def add():
        names = filedialog.askopenfilenames(parent=w, filetypes=[(_('Картинки'), '*.png *.webp *.gif *.jpg *.jpeg')])
        last = None
        for name in names:
            try:
                layers.append(new_layer(name, bg))
                last = len(layers) - 1
            except ValueError as exc:
                messagebox.showerror(_('Слои'), str(exc), parent=w)
        if last is not None:
            choose(last)

    def remove():
        if sel[0] is None:
            return
        layer = layers[sel[0]]
        if layer.get('commands') and not messagebox.askyesno(_('Слои'), _('У слоя есть команды. Удалить слой вместе с ними?'), parent=w):
            return
        layers.pop(sel[0])
        sel[0] = None
        load_fields()
        refresh_list()
        redraw()

    def shift(delta):
        i = sel[0]
        if i is None or not 0 <= i + delta < len(layers):
            return
        flush()
        layers[i], layers[i + delta] = layers[i + delta], layers[i]
        sel[0] = i + delta
        refresh_list(sel[0])
        redraw()

    for text, fn in ((_('Добавить PNG…'), add), (_('Удалить слой'), remove), (_('Ниже по списку'), lambda: shift(-1)), (_('Выше по списку'), lambda: shift(1))):
        ttk.Button(buttons, text=text, command=fn).pack(side='left', padx=3)
    for var in (name_var, scale_var, x_var, y_var, hl_var, once_var):
        var.trace_add('write', store)
    listbox.bind('<<ListboxSelect>>', on_select)
    canvas.bind('<ButtonPress-1>', press)
    canvas.bind('<B1-Motion>', motion)
    canvas.bind('<ButtonRelease-1>', release)

    def save():
        flush()
        result[0] = layers
        w.destroy()

    ttk.Button(footer, text=_('ОК'), command=save).pack(side='left')
    ttk.Button(footer, text=_('Отмена'), command=w.destroy).pack(side='right')
    refresh_list()
    redraw()
    if hasattr(a, 'theme'):
        a.theme.apply_window(w)
    wait(a, w)
    return result[0]
