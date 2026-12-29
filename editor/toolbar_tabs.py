import tkinter as tk
from tkinter import ttk
from support.i18n import _

HINTS = {
    'edge': _('Проходимость: ЛКМ — поставить стену на ребро клетки, ПКМ — убрать. Красная линия — стена, зелёная стрелка — разрешённое направление.'),
    'edge_free': _('Свободные границы: ЛКМ рядом с краем клетки — стена, ПКМ — убрать.'),
    'door': _('Дверь: щёлкните клетку, куда поставить дверь.'),
    'object': _('Объект: щелчок — поставить или выбрать, тянуть — переместить, ПКМ — удалить.'),
    'wall': _('Свободные препятствия: ЛКМ — поставить угол, ПКМ — убрать угол или удалить препятствие под курсором.'),
}
TABS = {
    'edge': _('Проходимость'),
    'edge_free': _('Проходимость'),
    'door': _('Проходимость'),
    'wall': _('Свободные препятствия'),
    'object': _('Объекты'),
}

def page(a, title):
    if not hasattr(a, 'tool_notebook'):
        a.tool_notebook = ttk.Notebook(a.window)
        a.tool_notebook.pack(fill='x', padx=4, pady=2)
        a.tool_pages = {}
        a.tool.trace_add('write', lambda *_ignored: on_tool(a))
    frame = ttk.Frame(a.tool_notebook, padding=(4, 4))
    a.tool_notebook.add(frame, text=title)
    a.tool_pages[title] = frame
    return frame

def on_tool(a):
    tool = a.tool.get()
    title = TABS.get(tool)
    if title in a.tool_pages:
        a.tool_notebook.select(a.tool_pages[title])
    if tool in HINTS:
        a.status.set(HINTS[tool])

def object_toolbar(a):
    from editor import objects_ui as ui
    a.object_def = None
    a.selected_object = None
    a.drag_object = None
    a.drag_offset = (0, 0)
    a.object_keys = []
    a.object_snap = tk.BooleanVar(value=False)
    a.object_var = tk.StringVar()
    bar = page(a, _('Объекты'))
    ttk.Radiobutton(bar, text=_('Объект'), variable=a.tool, value='object').pack(side='left', padx=5)
    a.object_box = ttk.Combobox(bar, textvariable=a.object_var, state='readonly', width=26)
    a.object_box.pack(side='left', padx=5)
    a.object_box.bind('<<ComboboxSelected>>', lambda e: ui.choose_def(a))
    ttk.Button(bar, text=_('Библиотека объектов…'), command=lambda: ui.manage(a)).pack(side='left', padx=5)
    ttk.Checkbutton(bar, text=_('Привязка к клеткам'), variable=a.object_snap).pack(side='left', padx=8)
    ttk.Button(bar, text=_('Свойства…'), command=lambda: ui.properties(a)).pack(side='left', padx=5)
    ttk.Button(bar, text=_('▼ Ниже'), command=lambda: ui.reorder_selected(a, 'down')).pack(side='left', padx=2)
    ttk.Button(bar, text=_('▲ Выше'), command=lambda: ui.reorder_selected(a, 'up')).pack(side='left', padx=2)
    ttk.Button(bar, text=_('На задний'), command=lambda: ui.reorder_selected(a, 'bottom')).pack(side='left', padx=2)
    ttk.Button(bar, text=_('На передний'), command=lambda: ui.reorder_selected(a, 'top')).pack(side='left', padx=2)

def install_object_toolbar():
    from editor import objects_ui
    objects_ui.add_toolbar = object_toolbar
