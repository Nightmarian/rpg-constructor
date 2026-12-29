import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from PIL import ImageTk
from project.schema import active_page
from editor.graphics_ui import preview
from editor.event_ui import show
from editor.text_wrap import wrap_text
from support.i18n import _

THUMB = 44
PAD = 6
MIN_ROW = 54
MAX_LINES = 3
SCROLLBAR = 18
FALLBACK = dict(field='#ffffff', fg='#000000', select='#3399ff', selected='#ffffff', bg='#f0f0f0')


class EventList:

    def __init__(self, a, parent):
        self.a = a
        self.photos = []
        self.entries = []
        self.rows = []
        self.drawn_width = 0
        self.frame = ttk.Frame(parent, width=240, padding=6)
        self.frame.pack(side='left', fill='y')
        self.frame.pack_propagate(False)
        ttk.Label(self.frame, text=_('События текущей карты')).pack(anchor='w')
        self.query = tk.StringVar()
        ttk.Entry(self.frame, textvariable=self.query).pack(fill='x', pady=6)
        ttk.Button(self.frame, text=_('Открыть выбранное'), command=self.edit).pack(side='bottom', fill='x', pady=5)
        holder = ttk.Frame(self.frame)
        holder.pack(fill='both', expand=True)
        self.scrollbar = ttk.Scrollbar(holder, orient='vertical')
        self.scrollbar.pack(side='right', fill='y')
        self.tree = tk.Canvas(holder, highlightthickness=0, borderwidth=0, takefocus=1, yscrollincrement=27, yscrollcommand=self.scrollbar.set)
        self.tree.pack(side='left', fill='both', expand=True)
        self.scrollbar.configure(command=self.tree.yview)
        self.font = self.pick_font()
        self.tree.bind('<Button-1>', self.click)
        self.tree.bind('<Double-1>', lambda e: self.edit())
        self.tree.bind('<MouseWheel>', self.wheel)
        self.tree.bind('<Configure>', self.resized)
        self.tree.bind('<Up>', lambda e: self.step(-1))
        self.tree.bind('<Down>', lambda e: self.step(1))
        self.query.trace_add('write', lambda *_ignored: self.refresh())
        self.refresh()

    def pick_font(self):
        style = ttk.Style()
        for name in ('Events.Treeview', 'Treeview'):
            spec = style.lookup(name, 'font')
            if spec:
                try:
                    return tkfont.Font(root=self.tree, font=spec)
                except tk.TclError:
                    pass
        return tkfont.nametofont('TkDefaultFont')

    def colors(self):
        result = dict(FALLBACK)
        found = getattr(getattr(self.a, 'theme', None), 'colors', None)
        if found:
            result.update({key: found[key] for key in FALLBACK if key in found})
        return result

    def refresh(self):
        if not self.tree.winfo_exists():
            return
        a = self.a
        self.photos = []
        self.entries = []
        needle = self.query.get().casefold()
        for i, e in enumerate(a.world.map['events'], 1):
            name = e.get('name', e['id'])
            caption = f"{i}. {name} ({e['x']}, {e['y']})"
            if needle not in (caption + ' ' + e['id']).casefold():
                continue
            pg = active_page(e, a.world.flags, a.world.self_flags, a.world.map_id + ':' + e['id']) or (e['pages'][0] if e['pages'] else None)
            try:
                photo = ImageTk.PhotoImage(preview(a.project, pg, (THUMB, THUMB))) if pg else None
            except Exception:
                photo = None
            if photo:
                self.photos.append(photo)
            self.entries.append((e, caption, photo))
        self.draw()

    def canvas_width(self):
        width = self.tree.winfo_width()
        return width if width > 1 else 240 - 12 - SCROLLBAR

    def draw(self):
        c = self.tree
        colors = self.colors()
        width = self.canvas_width()
        self.drawn_width = width
        top = c.canvasy(0)
        c.delete('all')
        c.configure(background=colors['field'])
        self.rows = []
        line_height = self.font.metrics('linespace')
        selected = self.a.selected
        y = 0
        for e, caption, photo in self.entries:
            x = PAD + (THUMB + PAD if photo else 0)
            lines = wrap_text(caption, self.font.measure, width - x - PAD, MAX_LINES)
            height = max(MIN_ROW, len(lines) * line_height + 2 * PAD)
            chosen = e['id'] == selected
            c.create_rectangle(0, y, width, y + height, fill=colors['select'] if chosen else colors['field'], outline='')
            c.create_line(0, y + height - 1, width, y + height - 1, fill=colors['bg'])
            middle = y + height / 2
            if photo:
                c.create_image(PAD, middle, image=photo, anchor='w')
            c.create_text(x, middle, text='\n'.join(lines), anchor='w', justify='left', fill=colors['selected'] if chosen else colors['fg'], font=self.font)
            self.rows.append((y, y + height, e))
            y += height
        total = max(y, 1)
        c.configure(scrollregion=(0, 0, width, total))
        c.yview_moveto(top / total)

    def resized(self, event):
        if abs(event.width - self.drawn_width) > 2:
            self.draw()

    def wheel(self, event):
        self.tree.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        return 'break'

    def row_at(self, y):
        y = self.tree.canvasy(y)
        return next((e for top, bottom, e in self.rows if top <= y < bottom), None)

    def click(self, event):
        self.tree.focus_set()
        e = self.row_at(event.y)
        if e is not None:
            self.choose(e)

    def choose(self, e):
        a = self.a
        if a.playing or a.job or a.modal:
            return
        a.selected = e['id']
        t = a.world.map['tile_size']
        a.cx = (e['x'] + 0.5) * t - a.canvas.winfo_width() / a.zoom / 2
        a.cy = (e['y'] + 0.5) * t - a.canvas.winfo_height() / a.zoom / 2
        a.cache = None
        self.draw()

    def step(self, delta):
        ids = [e['id'] for _ignored, _ignored, e in self.rows]
        if ids:
            current = ids.index(self.a.selected) if self.a.selected in ids else (-1 if delta > 0 else len(ids))
            index = max(0, min(len(ids) - 1, current + delta))
            self.choose(self.rows[index][2])
            self.see(index)
        return 'break'

    def see(self, index):
        top, bottom, _ignored = self.rows[index]
        total = self.rows[-1][1]
        view_top = self.tree.canvasy(0)
        view_height = self.tree.winfo_height()
        if top < view_top:
            self.tree.yview_moveto(top / total)
        elif bottom > view_top + view_height:
            self.tree.yview_moveto((bottom - view_height) / total)

    def edit(self):
        a = self.a
        if a.playing or a.job or a.modal:
            return
        e = next((e for e in a.world.map['events'] if e['id'] == a.selected), None)
        if e:
            show(a, e['x'], e['y'])
            a.invalidate()
