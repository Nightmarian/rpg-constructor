import math
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw
from engine.passage import inside_polygon
from support.i18n import _

RECT = _('Прямоугольник (2 клика по углам)')
POLY = _('Многоугольник (клики по углам)')
CLOSE_PX = 14
EDGE_PX = 8
TOOLS = ('wall', 'reach')

def storage_key(a):
    return 'reach_frames' if a.tool.get() == 'reach' else 'walls'

def add_toolbar(a):
    from editor.toolbar_tabs import page
    a.wall_draft = []
    a.wall_mode = tk.StringVar(value=RECT)
    a.wall_snap = tk.BooleanVar(value=False)
    if not hasattr(a, 'reach_view'):
        a.reach_view = tk.BooleanVar(value=True)
    a.reach_view.trace_add('write', lambda *_ignored: a.invalidate())
    bar = page(a, _('Свободные препятствия'))
    ttk.Radiobutton(bar, text=_('Свободные препятствия'), variable=a.tool, value='wall').pack(side='left', padx=5)
    ttk.Radiobutton(bar, text=_('Рамка досягаемости'), variable=a.tool, value='reach').pack(side='left', padx=5)
    ttk.Combobox(bar, textvariable=a.wall_mode, values=[RECT, POLY], state='readonly', width=34).pack(side='left', padx=5)
    ttk.Checkbutton(bar, text=_('Привязка к 1/4 клетки'), variable=a.wall_snap).pack(side='left', padx=5)
    ttk.Button(bar, text=_('Замкнуть'), command=lambda: finish(a)).pack(side='left', padx=4)
    ttk.Button(bar, text=_('Отмена'), command=lambda: cancel(a)).pack(side='left', padx=4)
    original = a.paint

    def paint(e, erase, drag):
        if a.tool.get() not in TOOLS:
            return original(e, erase, drag)
        a.canvas.focus_set()
        if a.playing or a.job:
            return None
        paint_wall(a, e.x / a.zoom + a.cx, e.y / a.zoom + a.cy, erase, drag)
        return None
    a.paint = paint
    a.tool.trace_add('write', lambda *_ignored: on_tool(a))
    a.wall_mode.trace_add('write', lambda *_ignored: cancel(a) if a.wall_draft else None)

def on_tool(a):
    if a.wall_draft:
        cancel(a)
    tool = a.tool.get()
    if tool == 'wall':
        a.obstacles.set(True)
    elif tool == 'reach':
        a.reach_view.set(True)

def snap(a, x, y):
    w, h = a.scene.size(a.project, a.world.map_id)
    if a.wall_snap.get():
        step = a.world.map['tile_size'] / 4
        x = round(x / step) * step
        y = round(y / step) * step
    return [round(max(0, min(w, x)), 1), round(max(0, min(h, y)), 1)]

def add_wall(a, points):
    reach = a.tool.get() == 'reach'
    a.world.map.setdefault(storage_key(a), []).append({'points': [list(p) for p in points]})
    a.wall_draft.clear()
    a.dirty = True
    a.status.set(_('Рамка досягаемости добавлена. ПКМ рядом с ней — удалить.') if reach else _('Свободное препятствие добавлено. ПКМ по нему — удалить.'))
    a.invalidate()

def finish(a):
    if len(a.wall_draft) < 3:
        a.status.set(_('Нужно минимум 3 угла.'))
        return
    add_wall(a, a.wall_draft)

def cancel(a):
    a.wall_draft.clear()
    a.status.set(_('Рисование препятствия отменено.'))
    a.invalidate()

def near_polygon(poly, x, y, tolerance):
    if inside_polygon(poly, x, y):
        return True
    j = len(poly) - 1
    for i in range(len(poly)):
        x1, y1 = poly[j]
        x2, y2 = poly[i]
        j = i
        dx = x2 - x1
        dy = y2 - y1
        length = dx * dx + dy * dy
        k = 0.0 if length == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length))
        if math.hypot(x - (x1 + k * dx), y - (y1 + k * dy)) <= tolerance:
            return True
    return False

def paint_wall(a, x, y, erase, drag):
    if drag:
        return
    reach = a.tool.get() == 'reach'
    walls = a.world.map.setdefault(storage_key(a), [])
    draft = a.wall_draft
    if erase:
        if draft:
            draft.pop()
            a.status.set(_('Последний угол убран.'))
        else:
            for wall in reversed(walls):
                hit = near_polygon(wall['points'], x, y, EDGE_PX / a.zoom) if reach else inside_polygon(wall['points'], x, y)
                if hit:
                    walls.remove(wall)
                    a.dirty = True
                    a.status.set(_('Рамка досягаемости удалена.') if reach else _('Свободное препятствие удалено.'))
                    break
        a.invalidate()
        return
    p = snap(a, x, y)
    if a.wall_mode.get() == RECT:
        if not draft:
            draft.append(p)
            a.status.set(_('Первый угол поставлен. Щёлкните противоположный угол.'))
        else:
            x1, y1 = draft[0]
            x2, y2 = p
            if abs(x2 - x1) < 2 or abs(y2 - y1) < 2:
                a.status.set(_('Слишком маленький прямоугольник, выберите другой угол.'))
                return
            add_wall(a, [[x1, y1], [x2, y1], [x2, y2], [x1, y2]])
            return
    else:
        if len(draft) >= 3 and math.hypot(x - draft[0][0], y - draft[0][1]) * a.zoom <= CLOSE_PX:
            finish(a)
            return
        draft.append(p)
        a.status.set(_('Углов: {0}. Щёлкните первый угол или «Замкнуть», чтобы закончить.').format(len(draft)))
    a.invalidate()

def render(a, image, polygons, draft, fill, edge, inner, edge_width, inner_width):
    if not polygons and not draft:
        return image
    z = a.zoom
    overlay = Image.new('RGBA', image.size)
    d = ImageDraw.Draw(overlay)

    def pt(p):
        return ((p[0] - a.cx) * z, (p[1] - a.cy) * z)
    for wall in polygons:
        pts = [pt(p) for p in wall.get('points', [])]
        if len(pts) < 3:
            continue
        d.polygon(pts, fill=fill)
        d.line(pts + [pts[0]], fill=edge, width=edge_width)
        d.line(pts + [pts[0]], fill=inner, width=inner_width)
    pts = [pt(p) for p in draft]
    if len(pts) > 1:
        d.line(pts, fill=(90, 255, 149, 255), width=3)
    for i, (x, y) in enumerate(pts):
        r = 8 if i == 0 else 5
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255) if i == 0 else (90, 255, 149, 255), outline=(20, 8, 12, 255), width=2)
    return Image.alpha_composite(image.convert('RGBA'), overlay).convert('RGB')

def draw_walls(a, image):
    draft = [] if a.tool.get() == 'reach' else getattr(a, 'wall_draft', [])
    return render(a, image, a.world.map.get('walls', []), draft, (150, 110, 255, 110), (20, 8, 12, 255), (170, 130, 255, 255), 8, 4)

def draw_reach(a, image):
    editing = a.tool.get() == 'reach'
    view = getattr(a, 'reach_view', None)
    shown = view is None or view.get()
    if not editing and not shown:
        return image
    draft = getattr(a, 'wall_draft', []) if editing else []
    frames = a.world.map.get('reach_frames', []) if shown else []
    return render(a, image, frames, draft, (60, 210, 230, 70), (8, 30, 40, 255), (80, 230, 245, 255), 6, 3)
