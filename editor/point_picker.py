import tkinter as tk
from tkinter import ttk
from PIL import ImageDraw, ImageTk
from editor.modal import wait
from support.i18n import _

MIN_CELL = 24
MAX_ZOOM = 8.0


def pick(a, p, map_id, current=None):
    if map_id not in p['maps']:
        return None
    m = p['maps'][map_id]
    t = m['tile_size']
    cols = m['width']
    rows = m['height']
    bw, bh = a.scene.size(p, map_id)
    screen_w = a.window.winfo_screenwidth()
    screen_h = a.window.winfo_screenheight()
    box_w = min(1400, max(640, screen_w - 160))
    box_h = min(860, max(420, screen_h - 220))
    state = dict(a.world.view_state())
    state['map_id'] = map_id
    chosen = [None]
    if current is not None and 0 <= current[0] < cols and 0 <= current[1] < rows:
        chosen[0] = (current[0], current[1])
    result = [None]
    photo = [None]
    v = dict(zoom=None, x=0.0, y=0.0, base=None, ox=0, oy=0, ix=0, iy=0, vw=bw, vh=bh, size=(0, 0))
    pending = [None]
    drag = [None]
    w = tk.Toplevel(a.window)
    w.title(_('Выберите точку: {0}').format(map_id))
    w.geometry(str(box_w + 36) + 'x' + str(box_h + 120))
    w.minsize(480, 360)
    hint = _('Клик — выбрать клетку. Колесо — прокрутка, Shift+колесо — вбок, Ctrl+колесо — масштаб, правая кнопка — перетаскивать карту.')
    info = tk.StringVar(value=hint)
    ttk.Label(w, textvariable=info, padding=6).pack(side='top', anchor='w')
    bar = ttk.Frame(w, padding=8)
    bar.pack(side='bottom', fill='x')
    area = ttk.Frame(w)
    area.pack(fill='both', expand=True, padx=8, pady=4)
    area.rowconfigure(0, weight=1)
    area.columnconfigure(0, weight=1)
    canvas = tk.Canvas(area, highlightthickness=0, cursor='crosshair')
    canvas.grid(row=0, column=0, sticky='nsew')
    vbar = ttk.Scrollbar(area, orient='vertical')
    vbar.grid(row=0, column=1, sticky='ns')
    hbar = ttk.Scrollbar(area, orient='horizontal')
    hbar.grid(row=1, column=0, sticky='ew')
    item = canvas.create_image(0, 0, anchor='nw')

    def canvas_size():
        return (max(1, canvas.winfo_width()), max(1, canvas.winfo_height()))

    def fit_zoom():
        cw, ch = canvas_size()
        return min(cw / bw, ch / bh)

    def render():
        if v['base'] is None:
            return
        image = v['base'].copy()
        zoom = v['zoom']
        if chosen[0] is not None:
            d = ImageDraw.Draw(image)
            x0 = (chosen[0][0] * t - v['ix']) * zoom
            y0 = (chosen[0][1] * t - v['iy']) * zoom
            x1 = x0 + t * zoom
            y1 = y0 + t * zoom
            d.rectangle((x0, y0, x1, y1), outline=(255, 220, 60), width=3)
            d.line((x0, y0, x1, y1), fill=(255, 220, 60), width=2)
            d.line((x0, y1, x1, y0), fill=(255, 220, 60), width=2)
        photo[0] = ImageTk.PhotoImage(image)
        canvas.itemconfig(item, image=photo[0])
        canvas.coords(item, v['ox'], v['oy'])

    def redraw():
        pending[0] = None
        if not w.winfo_exists() or v['zoom'] is None:
            return
        cw, ch = canvas_size()
        zoom = v['zoom']
        vw = min(bw, max(1, int(cw / zoom)))
        vh = min(bh, max(1, int(ch / zoom)))
        v['x'] = min(max(0.0, v['x']), float(bw - vw))
        v['y'] = min(max(0.0, v['y']), float(bh - vh))
        ix = int(round(v['x']))
        iy = int(round(v['y']))
        pw = max(1, round(vw * zoom))
        ph = max(1, round(vh * zoom))
        v['base'] = a.scene.draw(p, state, (pw, ph), (ix, iy), (vw, vh), True, False, True)
        v['ix'] = ix
        v['iy'] = iy
        v['vw'] = vw
        v['vh'] = vh
        v['ox'] = (cw - pw) // 2 if vw >= bw else 0
        v['oy'] = (ch - ph) // 2 if vh >= bh else 0
        hbar.set(ix / bw, (ix + vw) / bw)
        vbar.set(iy / bh, (iy + vh) / bh)
        render()

    def later(*_ignored):
        if pending[0] is not None:
            w.after_cancel(pending[0])
        pending[0] = w.after(30, redraw)

    def on_resize(event):
        cw, ch = canvas_size()
        if cw < 20 or ch < 20 or (cw, ch) == v['size']:
            return
        first = v['zoom'] is None
        v['size'] = (cw, ch)
        fit = fit_zoom()
        if first:
            v['zoom'] = max(fit, MIN_CELL / t) if fit * t < MIN_CELL else fit
            focus = chosen[0] if chosen[0] is not None else (0, 0)
            v['x'] = focus[0] * t + t / 2 - cw / v['zoom'] / 2
            v['y'] = focus[1] * t + t / 2 - ch / v['zoom'] / 2
        elif v['zoom'] < fit:
            v['zoom'] = fit
        later()

    def show_all():
        v['zoom'] = fit_zoom()
        v['x'] = 0.0
        v['y'] = 0.0
        later()

    def zoom_at(factor, ex, ey):
        old = v['zoom']
        new = min(MAX_ZOOM, max(fit_zoom(), old * factor))
        if new == old:
            return
        mx = v['ix'] + (ex - v['ox']) / old
        my = v['iy'] + (ey - v['oy']) / old
        v['zoom'] = new
        v['x'] = mx - (ex - v['ox']) / new
        v['y'] = my - (ey - v['oy']) / new
        later()

    def wheel(event):
        step = 1 if event.delta > 0 else -1
        if event.state & 4:
            zoom_at(1.25 if step > 0 else 0.8, event.x, event.y)
        elif event.state & 1:
            v['x'] -= step * t * 3
            later()
        else:
            v['y'] -= step * t * 3
            later()
        return 'break'

    def scroll_x(*args):
        if args[0] == 'moveto':
            v['x'] = float(args[1]) * bw
        else:
            n = int(args[1])
            v['x'] += n * (t * 3 if args[2] == 'units' else v['vw'] * 0.9)
        later()

    def scroll_y(*args):
        if args[0] == 'moveto':
            v['y'] = float(args[1]) * bh
        else:
            n = int(args[1])
            v['y'] += n * (t * 3 if args[2] == 'units' else v['vh'] * 0.9)
        later()

    def press_drag(event):
        drag[0] = (event.x, event.y, v['x'], v['y'])
        canvas.configure(cursor='fleur')

    def move_drag(event):
        if drag[0] is not None:
            v['x'] = drag[0][2] - (event.x - drag[0][0]) / v['zoom']
            v['y'] = drag[0][3] - (event.y - drag[0][1]) / v['zoom']
            later()

    def release_drag(event):
        drag[0] = None
        canvas.configure(cursor='crosshair')

    def cell_at(event):
        if v['zoom'] is None or v['base'] is None:
            return None
        if event.x < v['ox'] or event.y < v['oy']:
            return None
        mx = v['ix'] + (event.x - v['ox']) / v['zoom']
        my = v['iy'] + (event.y - v['oy']) / v['zoom']
        cx = int(mx // t)
        cy = int(my // t)
        if 0 <= cx < cols and 0 <= cy < rows:
            return (cx, cy)
        return None

    def move(event):
        c = cell_at(event)
        if c is not None:
            info.set(_('Клетка X={0}, Y={1}{2}').format(str(c[0]), str(c[1]), _(' | выбрано: {0}, {1}').format(str(chosen[0][0]), str(chosen[0][1])) if chosen[0] else ''))

    def click(event):
        c = cell_at(event)
        if c is not None:
            chosen[0] = c
            render()
            move(event)

    def ok(*_ignored):
        if chosen[0] is None:
            info.set(_('Сначала нажмите на клетку на карте'))
            return
        result[0] = chosen[0]
        w.destroy()

    hbar.configure(command=scroll_x)
    vbar.configure(command=scroll_y)
    canvas.bind('<Configure>', on_resize)
    canvas.bind('<Motion>', move)
    canvas.bind('<Button-1>', click)
    canvas.bind('<Double-Button-1>', lambda e: (click(e), ok()))
    canvas.bind('<MouseWheel>', wheel)
    canvas.bind('<ButtonPress-3>', press_drag)
    canvas.bind('<B3-Motion>', move_drag)
    canvas.bind('<ButtonRelease-3>', release_drag)
    ttk.Button(bar, text=_('ОК'), command=ok).pack(side='left')
    ttk.Button(bar, text=_('Показать всю карту'), command=show_all).pack(side='left', padx=12)
    ttk.Button(bar, text=_('Отмена'), command=w.destroy).pack(side='right')
    wait(a, w)
    return result[0]
