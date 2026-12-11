import json
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

RECENT = 'recent_projects.json'
MAX_RECENT = 8


def _recent_path(root):
    if getattr(sys, 'frozen', False):
        base = Path(os.environ.get('APPDATA') or Path.home()) / 'RPG-Constructor'
    else:
        base = root / 'projects'
    return base / RECENT


def load_recent(root):
    path = _recent_path(root)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return [Path(item) for item in data if Path(item).exists()]
    except Exception:
        return []


def remember(root, path):
    try:
        path = Path(path).resolve()
        items = [str(path)]
        for item in load_recent(root):
            if Path(item) != path:
                items.append(str(item))
        path.parent.mkdir(parents=True, exist_ok=True)
        _recent_path(root).parent.mkdir(parents=True, exist_ok=True)
        _recent_path(root).write_text(json.dumps(items[:MAX_RECENT], ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception:
        pass


def choose_project(root, parent):
    recent = load_recent(root)
    demo = root / 'assets' / 'demo_project.json'
    result = [None]

    window = tk.Toplevel(parent)
    window.title('Выбор проекта')
    window.geometry('780x560')
    window.minsize(700, 500)
    window.transient(parent)
    window.grab_set()

    outer = ttk.Frame(window, padding=24)
    outer.pack(fill='both', expand=True)
    outer.columnconfigure(0, weight=1)
    outer.rowconfigure(2, weight=1)

    ttk.Label(
        outer,
        text='Какой проект открыть?',
        font=('Segoe UI', 16, 'bold'),
    ).grid(row=0, column=0, sticky='w', pady=(0, 6))

    ttk.Label(
        outer,
        text='Выберите проект из списка или откройте файл проекта.',
        wraplength=700,
        justify='left',
    ).grid(row=1, column=0, sticky='w', pady=(0, 16))

    listing = ttk.Frame(outer)
    listing.grid(row=2, column=0, sticky='nsew')
    listing.columnconfigure(0, weight=1)
    listing.rowconfigure(0, weight=1)

    box = tk.Listbox(listing, font=('Segoe UI', 11), activestyle='dotbox')
    box.grid(row=0, column=0, sticky='nsew')
    scroll = ttk.Scrollbar(listing, command=box.yview)
    scroll.grid(row=0, column=1, sticky='ns')
    box.configure(yscrollcommand=scroll.set)

    items = []
    if demo.exists():
        items.append(('Демо-проект (пример)', demo))
    for path in recent:
        if path != demo:
            items.append((str(path), path))

    if not items:
        box.insert('end', 'Проекты пока не открывались.')
        box.configure(state='disabled')
    else:
        for title, path in items:
            box.insert('end', title)

    def use_selected(event=None):
        selection = box.curselection()
        if not selection or not items:
            return
        result[0] = items[selection[0]][1]
        window.destroy()

    box.bind('<Double-1>', use_selected)
    box.bind('<Return>', use_selected)

    buttons = ttk.Frame(outer)
    buttons.grid(row=3, column=0, sticky='ew', pady=(20, 0))
    buttons.columnconfigure(0, weight=1)

    left = ttk.Frame(buttons)
    left.grid(row=0, column=0, sticky='w')

    right = ttk.Frame(buttons)
    right.grid(row=0, column=1, sticky='e')

    def browse():
        path = filedialog.askopenfilename(
            parent=window,
            title='Открыть проект',
            filetypes=[('Проект RPG Constructor', '*.json'), ('Все файлы', '*.*')],
            initialdir=str(root / 'projects'),
        )
        if path:
            result[0] = Path(path)
            window.destroy()

    def demo_project():
        if demo.exists():
            result[0] = demo
            window.destroy()
        else:
            messagebox.showinfo('Демо-проект', 'Файл demo_project.json не найден.', parent=window)

    ttk.Button(left, text='Открыть', width=14, command=use_selected).pack(side='left')
    ttk.Button(left, text='Обзор…', width=14, command=browse).pack(side='left', padx=(10, 0))
    ttk.Button(left, text='Демо-проект', width=16, command=demo_project).pack(side='left', padx=(10, 0))
    ttk.Button(right, text='Выход', width=12, command=window.destroy).pack(side='right')

    window.protocol('WM_DELETE_WINDOW', window.destroy)
    parent.wait_window(window)
    if result[0] is not None:
        remember(root, result[0])
    return result[0]
