import tkinter as tk
from tkinter import ttk
from PIL import ImageDraw, ImageTk
from editor.modal import wait


def pick(a, p, map_id, current=None):
    if map_id not in p['maps']:
        return None
    m = p['maps'][map_id]
    t = m['tile_size']
    cols = m['width']
    rows = m['height']
    bw, bh = a.scene.size(p, map_id)
    box_w = min(1100, max(480, a.window.winfo_screenwidth() - 200))
    box_h = min(680, max(320, a.window.winfo_screenheight() - 260))
    zoom = min(box_w / bw, box_h / bh)
    pw = max(1, round(bw * zoom))
    ph = max(1, round(bh * zoom))
    state = dict(a.world.view_state())
    state['map_id'] = map_id
    base = a.scene.draw(p, state, (pw, ph), (0, 0), (bw, bh), True, False, True)
    cell = t * zoom
    chosen = [None]
    if current is not None and 0 <= current[0] < cols and 0 <= current[1] < rows:
        chosen[0] = (current[0], current[1])
    result = [None]
    photo = [None]
    w = tk.Toplevel(a.window)
    w.title('Выберите точку: ' + map_id)
    info = tk.StringVar(value='Нажмите на клетку, куда должен попасть герой')
    ttk.Label(w, textvariable=info, padding=6).pack(side='top', anchor='w')
    canvas = tk.Canvas(w, width=pw, height=ph, highlightthickness=0, cursor='crosshair')
    canvas.pack(padx=8, pady=4)
    item = canvas.create_image(0, 0, anchor='nw')

    def render():
        image = base.copy()
        if chosen[0] is not None:
            d = ImageDraw.Draw(image)
            x0 = chosen[0][0] * cell
            y0 = chosen[0][1] * cell
            x1 = x0 + cell
            y1 = y0 + cell
            d.rectangle((x0, y0, x1, y1), outline=(255, 220, 60), width=3)
            d.line((x0, y0, x1, y1), fill=(255, 220, 60), width=2)
            d.line((x0, y1, x1, y0), fill=(255, 220, 60), width=2)
        photo[0] = ImageTk.PhotoImage(image)
        canvas.itemconfig(item, image=photo[0])

    def cell_at(event):
        cx = int(event.x / cell)
        cy = int(event.y / cell)
        if 0 <= cx < cols and 0 <= cy < rows:
            return (cx, cy)
        return None

    def move(event):
        c = cell_at(event)
        if c is not None:
            info.set('Клетка X=' + str(c[0]) + ', Y=' + str(c[1]) + (' | выбрано: ' + str(chosen[0][0]) + ', ' + str(chosen[0][1]) if chosen[0] else ''))

    def click(event):
        c = cell_at(event)
        if c is not None:
            chosen[0] = c
            render()
            move(event)

    def ok(*_):
        if chosen[0] is None:
            info.set('Сначала нажмите на клетку на карте')
            return
        result[0] = chosen[0]
        w.destroy()

    canvas.bind('<Motion>', move)
    canvas.bind('<Button-1>', click)
    canvas.bind('<Double-Button-1>', lambda e: (click(e), ok()))
    bar = ttk.Frame(w, padding=8)
    bar.pack(fill='x')
    ttk.Button(bar, text='ОК', command=ok).pack(side='left')
    ttk.Button(bar, text='Отмена', command=w.destroy).pack(side='right')
    render()
    wait(a, w)
    return result[0]
