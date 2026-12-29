import tkinter as tk
from tkinter import ttk

HINTS = {
    'edge': 'Проходимость: ЛКМ — поставить стену на ребро клетки, ПКМ — убрать. Красная линия — стена, зелёная стрелка — разрешённое направление.',
    'edge_free': 'Свободные границы: ЛКМ рядом с краем клетки — стена, ПКМ — убрать.',
    'door': 'Дверь: щёлкните клетку, куда поставить дверь.',
    'object': 'Объект: щелчок — поставить или выбрать, тянуть — переместить, ПКМ — удалить.',
    'wall': 'Свободные препятствия: ЛКМ — поставить угол, ПКМ — убрать угол или удалить препятствие под курсором.',
}
TABS = {
    'edge': 'Проходимость',
    'edge_free': 'Проходимость',
    'door': 'Проходимость',
    'wall': 'Свободные препятствия',
    'object': 'Объекты',
}

def page(a, title):
    if not hasattr(a, 'tool_notebook'):
        a.tool_notebook = ttk.Notebook(a.window)
        a.tool_notebook.pack(fill='x', padx=4, pady=2)
        a.tool_pages = {}
        a.tool.trace_add('write', lambda *_: on_tool(a))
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
    bar = page(a, 'Объекты')
    ttk.Radiobutton(bar, text='Объект', variable=a.tool, value='object').pack(side='left', padx=5)
    a.object_box = ttk.Combobox(bar, textvariable=a.object_var, state='readonly', width=26)
    a.object_box.pack(side='left', padx=5)
    a.object_box.bind('<<ComboboxSelected>>', lambda e: ui.choose_def(a))
    ttk.Button(bar, text='Библиотека объектов…', command=lambda: ui.manage(a)).pack(side='left', padx=5)
    ttk.Checkbutton(bar, text='Привязка к клеткам', variable=a.object_snap).pack(side='left', padx=8)
    ttk.Button(bar, text='Свойства…', command=lambda: ui.properties(a)).pack(side='left', padx=5)
    ttk.Button(bar, text='▼ Ниже', command=lambda: ui.reorder_selected(a, 'down')).pack(side='left', padx=2)
    ttk.Button(bar, text='▲ Выше', command=lambda: ui.reorder_selected(a, 'up')).pack(side='left', padx=2)
    ttk.Button(bar, text='На задний', command=lambda: ui.reorder_selected(a, 'bottom')).pack(side='left', padx=2)
    ttk.Button(bar, text='На передний', command=lambda: ui.reorder_selected(a, 'top')).pack(side='left', padx=2)

def install_object_toolbar():
    from editor import objects_ui
    objects_ui.add_toolbar = object_toolbar
