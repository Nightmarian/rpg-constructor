import json
import os
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk
from editor.scroll_panel import ScrollPanel
from support.i18n import _

RECENT = 'recent_projects.json'
MAX_RECENT = 8
THUMB = (208, 117)
SELECT_BG = '#dbe9ff'
SELECT_FG = '#10243e'
SELECT_DIM = '#3d5a80'
LINE = '#c8ccd2'
DIM = '#6b7280'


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


def short_path(path, limit=56):
    text = str(path)
    if len(text) <= limit:
        return text
    parts = Path(path).parts
    if len(parts) < 3:
        return text[:limit - 1] + '…'
    tail = [parts[-1]]
    for part in reversed(parts[1:-1]):
        candidate = os.path.join(part, *tail)
        if len(parts[0]) + 2 + len(candidate) > limit:
            break
        tail.insert(0, part)
    return parts[0] + '…' + os.sep + os.path.join(*tail)


def read_info(path):
    info = dict(title=Path(path).stem, maps=None, image=None, start='')
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        info['title'] = str(data.get('name') or data.get('title') or info['title'])
        maps = data.get('maps') or {}
        info['maps'] = len(maps)
        info['start'] = str(data.get('start_map') or '')
        start = maps.get(data.get('start_map')) or next(iter(maps.values()), None)
        if start and start.get('image'):
            candidate = Path(path).parent / start['image']
            if candidate.is_file():
                info['image'] = candidate
    except Exception:
        pass
    return info


def placeholder(title):
    image = Image.new('RGB', THUMB, (52, 64, 86))
    try:
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.load_default(size=56)
        except TypeError:
            font = ImageFont.load_default()
        letter = (title.strip()[:1] or '?').upper()
        box = draw.textbbox((0, 0), letter, font=font)
        draw.text(((THUMB[0] - (box[2] - box[0])) // 2 - box[0], (THUMB[1] - (box[3] - box[1])) // 2 - box[1]), letter, fill=(180, 196, 224), font=font)
    except Exception:
        pass
    return image


def make_thumb(image_path, title):
    try:
        with Image.open(image_path) as im:
            im.thumbnail((THUMB[0] * 3, THUMB[1] * 3))
            return ImageOps.fit(im.convert('RGB'), THUMB, Image.Resampling.LANCZOS)
    except Exception:
        return placeholder(title)


def choose_project(root, parent):
    recent = load_recent(root)
    demo = root / 'assets' / 'guide_project.json'
    if not demo.exists():
        demo = root / 'assets' / 'demo_project.json'
    result = [None]
    window = tk.Toplevel(parent)
    window.title(_('Выбор проекта'))
    window.geometry('960x660')
    window.minsize(760, 520)
    window.transient(parent)
    window.grab_set()
    outer = ttk.Frame(window, padding=24)
    outer.pack(fill='both', expand=True)
    outer.columnconfigure(0, weight=1)
    outer.rowconfigure(2, weight=1)
    ttk.Label(outer, text=_('Какой проект открыть?'), font=('Segoe UI', 16, 'bold')).grid(row=0, column=0, sticky='w', pady=(0, 6))
    ttk.Label(outer, text=_('Выберите проект из списка или откройте файл проекта.')).grid(row=1, column=0, sticky='w', pady=(0, 14))
    panel = ScrollPanel(outer)
    panel.grid(row=2, column=0, sticky='nsew')
    status = tk.StringVar(value='')
    ttk.Label(outer, textvariable=status, wraplength=880, justify='left').grid(row=3, column=0, sticky='w', pady=(10, 0))
    items = []
    if demo.exists():
        items.append((_('Мини-гайд по движку'), demo))
    for path in recent:
        if path != demo and Path(path).name != 'demo_project.json':
            items.append((None, path))
    cards = []
    photos = []
    state = dict(index=None)
    base_bg = ttk.Style(window).lookup('TFrame', 'background') or window.cget('bg')

    def paint(i, selected):
        card = cards[i]
        bg = SELECT_BG if selected else base_bg
        card['frame'].configure(bg=bg, highlightbackground='#6aa0ff' if selected else LINE)
        for label, kind in card['labels']:
            fg = SELECT_FG if (selected and kind != 'dim') else SELECT_DIM if selected else DIM if kind == 'dim' else ''
            label.configure(bg=bg)
            if fg:
                label.configure(fg=fg)
            elif kind != 'dim':
                label.configure(fg=card['fg'])

    def select(i, scroll=False):
        if not cards:
            return
        i = max(0, min(len(cards) - 1, i))
        if state['index'] is not None and state['index'] != i:
            paint(state['index'], False)
        state['index'] = i
        paint(i, True)
        status.set(_('Путь: {0}').format(str(items[i][1])))
        if scroll:
            window.update_idletasks()
            total = max(1, panel.content.winfo_height())
            panel.canvas.yview_moveto(max(0.0, (cards[i]['frame'].winfo_y() - 8) / total))

    def use_selected(event=None):
        if state['index'] is None:
            return
        result[0] = items[state['index']][1]
        window.destroy()

    def bind_card(widget, i):
        widget.bind('<Button-1>', lambda e, i=i: select(i), add='+')
        widget.bind('<Double-1>', use_selected, add='+')
        for child in widget.winfo_children():
            bind_card(child, i)

    if not items:
        ttk.Label(panel.content, text=_('Проекты пока не открывались. Нажмите «Обзор…», чтобы выбрать файл проекта.'), padding=20).pack(anchor='w')
    for i, (title, path) in enumerate(items):
        info = read_info(path)
        name = title or info['title']
        frame = tk.Frame(panel.content, bg=base_bg, highlightthickness=2, highlightbackground=LINE, cursor='hand2', padx=10, pady=10)
        frame.pack(fill='x', pady=5)
        frame.columnconfigure(1, weight=1)
        photo = ImageTk.PhotoImage(placeholder(name))
        photos.append(photo)
        thumb = tk.Label(frame, image=photo, bd=0)
        thumb.grid(row=0, column=0, rowspan=3, padx=(0, 14))
        head = tk.Label(frame, text=name, font=('Segoe UI', 13, 'bold'), anchor='w', bg=base_bg)
        head.grid(row=0, column=1, sticky='ew')
        details = []
        try:
            details.append(_('Изменён {0}').format(datetime.fromtimestamp(Path(path).stat().st_mtime).strftime('%d.%m.%Y %H:%M')))
        except OSError:
            pass
        if info['maps']:
            details.append(_('Карт: {0}').format(str(info['maps'])))
        sub = tk.Label(frame, text='  ·  '.join(details), font=('Segoe UI', 10), anchor='w', bg=base_bg)
        sub.grid(row=1, column=1, sticky='ew')
        where = tk.Label(frame, text=short_path(path), font=('Segoe UI', 9), anchor='w', bg=base_bg)
        where.grid(row=2, column=1, sticky='ew')
        cards.append(dict(frame=frame, thumb=thumb, labels=[(head, 'main'), (sub, 'dim'), (where, 'dim')], fg=head.cget('fg'), info=info, name=name))
        paint(i, False)
        bind_card(frame, i)
    if cards:
        select(0)

    def load_thumbs(i=0):
        if i >= len(cards) or not window.winfo_exists():
            return
        card = cards[i]
        if card['info']['image']:
            photo = ImageTk.PhotoImage(make_thumb(card['info']['image'], card['name']))
            photos.append(photo)
            card['thumb'].configure(image=photo)
        window.after(10, lambda: load_thumbs(i + 1))
    window.after(30, load_thumbs)
    window.bind('<Up>', lambda e: select((state['index'] or 0) - 1, True))
    window.bind('<Down>', lambda e: select((state['index'] or 0) + 1, True))
    window.bind('<Return>', use_selected)
    buttons = ttk.Frame(outer)
    buttons.grid(row=4, column=0, sticky='ew', pady=(16, 0))
    buttons.columnconfigure(0, weight=1)
    left = ttk.Frame(buttons)
    left.grid(row=0, column=0, sticky='w')
    right = ttk.Frame(buttons)
    right.grid(row=0, column=1, sticky='e')

    def browse():
        path = filedialog.askopenfilename(parent=window, title=_('Открыть проект'), filetypes=[(_('Проект RPG Constructor'), '*.json'), (_('Все файлы'), '*.*')], initialdir=str(root / 'projects'))
        if path:
            result[0] = Path(path)
            window.destroy()

    def demo_project():
        if demo.exists():
            result[0] = demo
            window.destroy()
        else:
            messagebox.showinfo(_('Демо-проект'), _('Мини-гайд не найден: запустите tools/make_guide.py.'), parent=window)
    ttk.Button(left, text=_('Открыть'), width=14, command=use_selected).pack(side='left')
    ttk.Button(left, text=_('Обзор…'), width=14, command=browse).pack(side='left', padx=(10, 0))
    ttk.Button(left, text=_('Демо-проект'), width=16, command=demo_project).pack(side='left', padx=(10, 0))
    ttk.Button(right, text=_('Выход'), width=12, command=window.destroy).pack(side='right')
    window.protocol('WM_DELETE_WINDOW', window.destroy)
    parent.wait_window(window)
    if result[0] is not None:
        remember(root, result[0])
    return result[0]
