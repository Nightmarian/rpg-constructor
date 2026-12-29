import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageDraw, ImageTk
from editor.modal import wait
from editor.scroll_panel import ScrollPanel, fit_dialog
from engine.thumbnail import preview
from support.i18n import _

def edit(a, p, key):
    s = p['profiles'][key]
    w = tk.Toplevel(a.window)
    w.title(_('Размер и опора ресурса'))
    fit_dialog(w, 620, 640)
    footer = ttk.Frame(w, padding=8)
    footer.pack(side='bottom', fill='x')
    scroll = ScrollPanel(w)
    scroll.pack(fill='both', expand=True)
    content = scroll.content
    vars = {}
    fw, fh = s['frame_size']
    ttk.Label(content, text=s['name'] + _(' — кадр {0}×{1} px\nНастройки общие для всех событий с этим ресурсом.').format(fw, fh)).pack(padx=15, pady=10)
    for name, title, value in [('scale', _('Масштаб (1 = исходный)'), s.get('scale', 1)), ('x', _('Точка опоры X'), s['anchor'][0]), ('y', _('Точка опоры Y'), s['anchor'][1]), ('fps', _('Автоанимация, кадров/с (0 = выкл)'), s.get('auto_fps', 0))]:
        f = ttk.Frame(content, padding=5)
        f.pack(fill='x')
        ttk.Label(f, text=title, width=32).pack(side='left')
        v = tk.StringVar(value=str(value))
        vars[name] = v
        ttk.Entry(f, textvariable=v).pack(side='left')
    ttk.Label(content, text=_('Автоанимация листает кадры сама, без движения (огонь, вода, свеча).\nХодьбу NPC и героя она не заменяет.')).pack(padx=10, pady=4)
    canvas = tk.Canvas(content, width=300, height=250, bg='#303643')
    canvas.pack(padx=10, pady=8)
    photos = []

    def values():
        import math
        scale = float(vars['scale'].get().replace(',', '.'))
        x = float(vars['x'].get().replace(',', '.'))
        y = float(vars['y'].get().replace(',', '.'))
        fps = float(vars['fps'].get().replace(',', '.') or 0)
        if not math.isfinite(scale + x + y + fps) or not (0.1 <= scale <= 8 and 0 <= x <= fw and (0 <= y <= fh)):
            raise ValueError(_('Масштаб 0.1–8; опора внутри кадра'))
        if not 0 <= fps <= 60:
            raise ValueError(_('Автоанимация: от 0 до 60 кадров в секунду'))
        return (scale, x, y, fps)

    def draw():
        try:
            scale, x, y, fps = values()
            with Image.open(s['file']) as sheet:
                im = sheet.convert('RGBA').crop((0, 0, fw, fh))
            z = min(280 / fw, 220 / fh)
            im = im.resize((max(1, round(fw * z)), max(1, round(fh * z))), Image.Resampling.NEAREST)
            photo = ImageTk.PhotoImage(im)
            photos[:] = [photo]
            canvas.delete('all')
            canvas.create_image(10, 10, anchor='nw', image=photo)
            cx = 10 + x * z
            cy = 10 + y * z
            canvas.create_line(cx - 8, cy, cx + 8, cy, fill='#ffcf55', width=3)
            canvas.create_line(cx, cy - 8, cx, cy + 8, fill='#ffcf55', width=3)
            label.config(text=_('На карте: {0} × {1} px').format(round(fw * scale), round(fh * scale)))
        except ValueError:
            pass

    def click(e):
        vars['x'].set(round(max(0, min(fw, (e.x - 10) / min(280 / fw, 220 / fh)))))
        vars['y'].set(round(max(0, min(fh, (e.y - 10) / min(280 / fw, 220 / fh)))))
        draw()
    canvas.bind('<Button-1>', click)
    label = ttk.Label(content)
    label.pack()

    def save():
        try:
            scale, x, y, fps = values()
            s.update(scale=scale, anchor=[x, y])
            if fps > 0:
                s['auto_fps'] = fps
            else:
                s.pop('auto_fps', None)
            w.destroy()
        except ValueError as exc:
            messagebox.showerror(_('Размер'), str(exc), parent=w)
    for var in vars.values():
        var.trace_add('write', lambda *_ignored: draw())
    ttk.Button(footer, text=_('Применить'), command=save).pack(pady=10)
    draw()
    wait(a, w)
