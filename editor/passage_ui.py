import tkinter as tk
from tkinter import ttk
from engine.passage import VECTORS, OPPOSITE
from support.i18n import _

def toolbar(a):
    from editor.toolbar_tabs import page, install_object_toolbar
    bar = page(a, _('Проходимость'))
    ttk.Radiobutton(bar, text=_('Проходимость'), variable=a.tool, value='edge').pack(side='left', padx=5)
    a.edge_direction = tk.StringVar(value=_('Вправо →'))
    ttk.Combobox(bar, textvariable=a.edge_direction, values=[_('Вниз ↓'), _('Влево ←'), _('Вправо →'), _('Вверх ↑')], state='readonly', width=12).pack(side='left', padx=5)
    a.edge_mode = tk.StringVar(value=_('Стена в обе стороны'))
    ttk.Combobox(bar, textvariable=a.edge_mode, values=[_('Стена в обе стороны'), _('Запрет выхода в одну сторону')], state='readonly', width=29).pack(side='left', padx=5)
    ttk.Radiobutton(bar, text=_('Дверь…'), variable=a.tool, value='door').pack(side='left', padx=8)
    from editor.free_edges import add_toolbar
    add_toolbar(a, bar)
    ttk.Button(bar, text=_('Размер героя…'), command=lambda: a.action('hero_size')).pack(side='right')
    from editor.wall_tools import add_toolbar as add_wall_toolbar
    add_wall_toolbar(a)
    from editor.layers_ui import add_toolbar as add_layers_toolbar
    add_layers_toolbar(a)
    install_object_toolbar()

def paint(a, x, y, erase):
    direction = [_('Вниз ↓'), _('Влево ←'), _('Вправо →'), _('Вверх ↑')].index(a.edge_direction.get())
    m = a.world.map
    edges = m.setdefault('edges', [])
    targets = [[x, y, direction]]
    if a.edge_mode.get() == _('Стена в обе стороны'):
        dx, dy = VECTORS[direction]
        nx = x + dx
        ny = y + dy
        if 0 <= nx < m['width'] and 0 <= ny < m['height']:
            targets.append([nx, ny, OPPOSITE[direction]])
    for edge in targets:
        if erase:
            if edge in edges:
                edges.remove(edge)
        elif edge not in edges:
            edges.append(edge)
    a.dirty = True
    a.invalidate()
