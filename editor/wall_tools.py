import math
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw
from engine.passage import inside_polygon

RECT = 'Прямоугольник (2 клика по углам)'
POLY = 'Многоугольник (клики по углам)'
CLOSE_PX = 14

def add_toolbar(a):
    from editor.toolbar_tabs import page
    a.wall_draft = []
    a.wall_mode = tk.StringVar(value=RECT)
    a.wall_snap = tk.BooleanVar(value=False)
    bar = page(a, 'Свободные препятствия')
    ttk.Radiobutton(bar, text='Свободные препятствия', variable=a.tool, value='wall').pack(side='left', padx=5)
    ttk.Combobox(bar, textvariable=a.wall_mode, values=[RECT, POLY], state='readonly', width=34).pack(side='left', padx=5)
    ttk.Checkbutton(bar, text='Привязка к 1/4 клетки', variable=a.wall_snap).pack(side='left', padx=5)
    ttk.Button(bar, text='Замкнуть', command=lambda: finish(a)).pack(side='left', padx=4)
    ttk.Button(bar, text='Отмена', command=lambda: cancel(a)).pack(side='left', padx=4)
    original = a.paint

    def paint(e, erase, drag):
        if a.tool.get() != 'wall':
            return original(e, erase, drag)
        a.canvas.focus_set()
        if a.playing or a.job:
            return None
        paint_wall(a, e.x / a.zoom + a.cx, e.y / a.zoom + a.cy, erase, drag)
        return None
    a.paint = paint
    a.tool.trace_add('write', lambda *_: on_tool(a))
    a.wall_mode.trace_add('write', lambda *_: cancel(a) if a.wall_draft else None)

def on_tool(a):
    if a.tool.get() == 'wall':
        a.obstacles.set(True)
    elif a.wall_draft:
        cancel(a)

def snap(a, x, y):
    w, h = a.scene.size(a.project, a.world.map_id)
    if a.wall_snap.get():
        step = a.world.map['tile_size'] / 4
        x = round(x / step) * step
        y = round(y / step) * step
    return [round(max(0, min(w, x)), 1), round(max(0, min(h, y)), 1)]

def add_wall(a, points):
    a.world.map.setdefault('walls', []).append({'points': [list(p) for p in points]})
    a.wall_draft.clear()
    a.dirty = True
    a.status.set('Свободное препятствие добавлено. ПКМ по нему — удалить.')
    a.invalidate()

def finish(a):
    if len(a.wall_draft) < 3:
        a.status.set('Нужно минимум 3 угла.')
        return
    add_wall(a, a.wall_draft)

def cancel(a):
    a.wall_draft.clear()
    a.status.set('Рисование препятствия отменено.')
    a.invalidate()

def paint_wall(a, x, y, erase, drag):
    if drag:
        return
    walls = a.world.map.setdefault('walls', [])
    draft = a.wall_draft
    if erase:
        if draft:
            draft.pop()
            a.status.set('Последний угол убран.')
        else:
            for wall in reversed(walls):
                if inside_polygon(wall['points'], x, y):
                    walls.remove(wall)
                    a.dirty = True
                    a.status.set('Свободное препятствие удалено.')
                    break
        a.invalidate()
        return
    p = snap(a, x, y)
    if a.wall_mode.get() == RECT:
        if not draft:
            draft.append(p)
            a.status.set('Первый угол поставлен. Щёлкните противоположный угол.')
        else:
            x1, y1 = draft[0]
            x2, y2 = p
            if abs(x2 - x1) < 2 or abs(y2 - y1) < 2:
                a.status.set('Слишком маленький прямоугольник, выберите другой угол.')
                return
            add_wall(a, [[x1, y1], [x2, y1], [x2, y2], [x1, y2]])
            return
    else:
        if len(draft) >= 3 and math.hypot(x - draft[0][0], y - draft[0][1]) * a.zoom <= CLOSE_PX:
            finish(a)
            return
        draft.append(p)
        a.status.set(f'Углов: {len(draft)}. Щёлкните первый угол или «Замкнуть», чтобы закончить.')
    a.invalidate()

def draw_walls(a, image):
    walls = a.world.map.get('walls', [])
    draft = getattr(a, 'wall_draft', [])
    if not walls and not draft:
        return image
    z = a.zoom
    overlay = Image.new('RGBA', image.size)
    d = ImageDraw.Draw(overlay)

    def pt(p):
        return ((p[0] - a.cx) * z, (p[1] - a.cy) * z)
    for wall in walls:
        pts = [pt(p) for p in wall.get('points', [])]
        if len(pts) < 3:
            continue
        d.polygon(pts, fill=(150, 110, 255, 110))
        d.line(pts + [pts[0]], fill=(20, 8, 12, 255), width=8)
        d.line(pts + [pts[0]], fill=(170, 130, 255, 255), width=4)
    pts = [pt(p) for p in draft]
    if len(pts) > 1:
        d.line(pts, fill=(90, 255, 149, 255), width=3)
    for i, (x, y) in enumerate(pts):
        r = 8 if i == 0 else 5
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255) if i == 0 else (90, 255, 149, 255), outline=(20, 8, 12, 255), width=2)
    return Image.alpha_composite(image.convert('RGBA'), overlay).convert('RGB')
