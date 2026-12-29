from tkinter import ttk
from editor.edge_edit import closest_edge, set_wall
from support.i18n import _

def add_toolbar(a, bar=None):
    if bar is None:
        bar = ttk.Frame(a.window, padding=(4, 0, 4, 3))
        bar.pack(fill='x')
    ttk.Radiobutton(bar, text=_('Свободные границы'), variable=a.tool, value='edge_free').pack(side='left', padx=5)

def paint_free(a, x, y, erase=False):
    edge = closest_edge(a.world.map, x, y)
    if edge is None:
        return
    cx, cy, direction = edge
    changed = set_wall(a.world.map, cx, cy, direction, not erase)
    if changed:
        a.dirty = True
        a.invalidate()
    a.status.set(_('Граница ({0}, {1}), {2}: {3}').format(str(cx), str(cy), [_('низ'), _('лево'), _('право'), _('верх')][direction], _('открыта') if erase else _('стена')))
