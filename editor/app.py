import sys
import time
import math
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, simpledialog
from PIL import Image, ImageTk
from project import storage
from project.schema import active_page
from engine.world import World
from engine.scene import Scene
from engine.player import Player
from engine.areas import size as area_size, bounds as area_bounds
from support.keys import normalize
from editor.menus import build
from editor.actions import perform
from editor.event_ui import show as edit_event
from editor.templates import lever
from editor.project_picker import choose_project
from support.i18n import _


class App:

    def __init__(self, root, log, records, log_path):
        self.root = root
        self.log = log
        self.records = records
        self.log_path = log_path
        self.window = tk.Tk()
        self.window.title('RPG Constructor 1.7.0')
        self.window.geometry('1320x870')
        self.window.minsize(1150, 650)

        if getattr(sys, 'frozen', False):
            icon_path = Path(getattr(sys, '_MEIPASS', Path('.'))) / 'icon.ico'
        else:
            icon_path = root / 'Иконка' / 'icon.ico'

        if icon_path.exists():
            try:
                self.window.iconbitmap(default=str(icon_path))
            except Exception:
                log.exception('Window icon failed')

        ttk.Style().configure('TButton', padding=(6, 6))

        chosen = choose_project(root, self.window)
        if chosen is None:
            self.window.destroy()
            raise SystemExit

        self.project = storage.load(chosen, root)
        self.scene = Scene(root, self.project)
        self.world = World(root, self.project)
        self.path = Path(chosen)

        self.grid = tk.BooleanVar(value=True)
        self.marks = tk.BooleanVar(value=True)
        self.obstacles = tk.BooleanVar(value=True)
        self.collisions = tk.BooleanVar(value=True)
        self.tool = tk.StringVar(value='event')
        self.status = tk.StringVar(value=_('Двойной щелчок по событию — страницы. Щелчок — выбрать, тянуть — переместить, голубые квадраты по углам — растянуть. Ctrl+C / Ctrl+V / Ctrl+D — копировать, вставить, дублировать. Delete — удалить.'))
        self.playing = False
        self.recording = False
        self.dirty = False
        self.running = True
        self.job = None
        self.take = None
        self.samples = []
        self.keys = set()
        self.zoom = 0.6
        self.cx = 0.0
        self.cy = 0.0
        self.last = time.perf_counter()
        self.modal = 0
        self.revision = 0
        self.cache = None
        self.selected = None
        self.event_drag = None
        self.event_clip = None
        self.hover = None
        self.log_window = None

        (root / 'recordings').mkdir(exist_ok=True)
        build(self)

        from editor.passage_ui import toolbar
        toolbar(self)

        from editor.objects_ui import add_toolbar
        add_toolbar(self)

        ttk.Button(self.window, text=_('Играть'), command=self.open_game).pack(side='bottom', anchor='e', padx=8, pady=4)
        ttk.Label(self.window, textvariable=self.status, anchor='w', padding=5).pack(side='bottom', fill='x')

        body = ttk.Frame(self.window)
        body.pack(fill='both', expand=True)

        from editor.event_list import EventList
        self.event_list = EventList(self, body)

        self.canvas = tk.Canvas(body, bg='#161a22', highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.item = self.canvas.create_image(0, 0, anchor='nw')

        self.canvas.bind('<Button-1>', lambda e: self.paint(e, False, False))
        self.canvas.bind('<B1-Motion>', lambda e: self.paint(e, False, True))
        self.canvas.bind('<ButtonRelease-1>', self.release)
        self.canvas.bind('<Motion>', self.motion)
        self.canvas.bind('<Button-3>', lambda e: self.paint(e, True, False))
        self.canvas.bind('<B3-Motion>', lambda e: self.paint(e, True, True))
        self.canvas.bind('<Double-1>', self.open_event)
        self.canvas.bind('<MouseWheel>', self.wheel)
        from editor.layer_drag import install as install_layer_drag
        install_layer_drag(self)

        

        self.window.bind('<KeyPress>', self.key_down)
        self.window.bind('<Control-KeyPress>', self.control_key)
        from editor.keyboard import install as install_keyboard
        install_keyboard(self.window)
        self.window.bind('<KeyRelease>', lambda e: self.keys.discard(normalize(e.keysym, e.keycode)))
        self.window.bind('<FocusOut>', lambda e: self.keys.clear())
        self.window.protocol('WM_DELETE_WINDOW', lambda: self.action('quit'))
        self.window.report_callback_exception = lambda k, v, t: self.log.error('Tk callback', exc_info=(k, v, t))

        self.tool.trace_add('write', lambda *_ignored: self.invalidate())
        self.refresh_maps()
        self.window.after(120, self.fit)

        from editor.theme import ThemeManager
        self.theme = ThemeManager(self)
        self.theme.install()

    def open_game(self):
        from editor.game_window import GameWindow
        GameWindow(self)

    def invalidate(self):
        self.revision += 1
        self.cache = None
        self.world.npcs.invalidate()

        if not self.running:
            return

        try:
            if hasattr(self, 'event_list') and self.event_list.tree.winfo_exists():
                self.event_list.refresh()
        except tk.TclError:
            pass

    def reload_scene(self):
        self.scene = Scene(self.root, self.project)
        self.invalidate()

    def refresh_maps(self):
        self.map_box['values'] = list(self.project['maps'])
        self.map_var.set(self.world.map_id)

        if hasattr(self, 'object_box'):
            from editor.objects_ui import refresh_toolbar
            refresh_toolbar(self)
            self.selected_object = None

    def choose_map(self):
        if self.playing or self.job:
            self.refresh_maps()
            return

        self.world.map_id = self.map_var.get()
        self.world.player = Player(self.world.map['spawn'])
        self.world.dialogue = []
        self.world.choice = None
        self.world.pending = []
        self.selected = None
        self.selected_object = None
        self.fit()
        self.canvas.focus_set()

    def action(self, name):
        self.modal += 1
        self.keys.clear()

        try:
            perform(self, name)
        except Exception:
            self.log.exception('Action=%s map=%s', name, self.world.map_id)
            self.status.set(_('Ошибка: Вид → Журнал'))
            self.show_log()
        finally:
            self.modal -= 1
            self.keys.clear()
            self.last = time.perf_counter()
            self.invalidate()

            if self.running:
                self.canvas.focus_set()

    def record_sample(self):
        if self.recording:
            self.samples.append(self.world.snapshot(time.perf_counter() - self.record_start))

    def key_down(self, e):
        if e.widget != self.canvas or self.modal or self.job:
            return

        key = normalize(e.keysym, e.keycode)
        first = key not in self.keys
        self.keys.add(key)
        world = self.world

        if self.playing and world.choice is not None:
            if key == 'Escape' and world.choice_cancelable():
                if first:
                    world.cancel_choice()
                    self.record_sample()
                self.keys.discard('Escape')
                return

            if key in ('Up', 'Down', 'w', 's'):
                if first:
                    world.choice_step(-1 if key in ('Up', 'w') else 1)
                    self.record_sample()
                return

        if first and key == 'Delete' and (not self.playing):
            self.action('delete_event')
        elif first and key in ('space', 'Return') and self.playing:
            try:
                world.interact()
                self.record_sample()
            except Exception:
                self.log.exception('Interact map=%s', world.map_id)
                self.show_log()

    def control_key(self, e):
        if e.widget != self.canvas or self.modal or self.job or self.playing or (self.tool.get() != 'event'):
            return None

        command = {67: 'copy', 86: 'paste', 68: 'duplicate'}.get(e.keycode)
        if command is None:
            return None

        self.event_command(command)
        return 'break'

    def event_command(self, name):
        if self.playing or self.job:
            return

        from editor import event_tools as tools
        m = self.world.map
        event = next((ev for ev in m['events'] if ev['id'] == self.selected), None)

        try:
            if name == 'size':
                if event is None:
                    raise ValueError(_('Выберите событие одним щелчком инструментом «Событие / выбор».'))

                w, h = tools.size(event)
                text = simpledialog.askstring(
                    _('Размер события'),
                    _('Ширина и высота в клетках, например 3x2:'),
                    initialvalue=str(w) + 'x' + str(h),
                    parent=self.window
                )

                if text is None:
                    return

                new_w, new_h = tools.parse_size(text)
                tools.resize(m, event, new_w, new_h)
                self.dirty = True
                self.status.set(_('Размер события: {0}×{1} клеток.').format(str(new_w), str(new_h)))
                self.invalidate()
                return

            if name == 'copy':
                if event is None:
                    raise ValueError(_('Выберите событие одним щелчком инструментом «Событие / выбор».'))

                self.event_clip = tools.copy_event(event)
                self.status.set(_('Скопировано: {0}. Ctrl+V — вставить.').format(event.get('name', event['id'])))
                return

            if name == 'paste':
                if self.event_clip is None:
                    raise ValueError(_('Сначала скопируйте событие (Ctrl+C).'))

                x, y = self.hover or (
                    int(m['spawn'][0] // m['tile_size']),
                    int(m['spawn'][1] // m['tile_size'])
                )
                new = tools.paste(m, self.event_clip, x, y)
            else:
                if event is None:
                    raise ValueError(_('Выберите событие одним щелчком инструментом «Событие / выбор».'))

                new = tools.duplicate(m, event)

        except ValueError as exc:
            messagebox.showinfo(_('Событие'), str(exc), parent=self.window)
            return

        self.selected = new['id']
        self.dirty = True
        self.status.set(_('Создано событие «{0}» в клетке ({1}, {2}).').format(new.get('name', new['id']), str(new['x']), str(new['y'])))
        self.invalidate()

    def motion(self, e):
        t = self.world.map['tile_size']
        self.hover = (
            math.floor((e.x / self.zoom + self.cx) / t),
            math.floor((e.y / self.zoom + self.cy) / t)
        )

    def release(self, e):
        drag = self.event_drag
        self.event_drag = None

        if drag and drag['moved']:
            self.status.set(
                _('Размер события изменён.')
                if drag.get('mode') == 'resize'
                else _('Событие перемещено.')
            )

    def hit_handle(self, e):
        event = next((v for v in self.world.map['events'] if v['id'] == self.selected), None)

        if event is None:
            return None

        from editor.event_area import screen_box
        left, top, right, bottom = screen_box(self, event)

        for name, hx, hy in (
            ('br', right, bottom),
            ('tr', right, top),
            ('bl', left, bottom),
            ('tl', left, top)
        ):
            if abs(e.x - hx) <= 12 and abs(e.y - hy) <= 12:
                return name

        return None

    def drag_event(self, x, y):
        from editor import event_tools as tools
        m = self.world.map
        t = m['tile_size']
        event = next((ev for ev in m['events'] if ev['id'] == self.event_drag['id']), None)

        if event is None:
            return

        tx = math.floor(x / t) + self.event_drag['dx']
        ty = math.floor(y / t) + self.event_drag['dy']

        if (tx, ty) == (event['x'], event['y']):
            return

        try:
            tools.move(m, event, tx, ty)
        except ValueError:
            return

        self.event_drag['moved'] = True
        self.dirty = True
        self.invalidate()

    def resize_event(self, x, y):
        from editor import event_tools as tools
        m = self.world.map
        t = m['tile_size']
        event = next((ev for ev in m['events'] if ev['id'] == self.event_drag['id']), None)

        if event is None:
            return

        corner = self.event_drag['corner']
        if self.event_drag.get('free'):
            self.resize_free(event, x, y, corner)
            return
        self.snap_edges(event, corner)
        cx = math.floor(x / t)
        cy = math.floor(y / t)
        old_left, old_top, w, h = area_bounds(event)

        left = old_left
        top = old_top
        right = old_left + w - 1
        bottom = old_top + h - 1

        if corner[1] == 'l':
            left = min(max(cx, 0), event['x'])
        else:
            right = max(min(cx, m['width'] - 1), event['x'])

        if corner[0] == 't':
            top = min(max(cy, 0), event['y'])
        else:
            bottom = max(min(cy, m['height'] - 1), event['y'])

        new = (left, top, right - left + 1, bottom - top + 1)

        if new == (old_left, old_top, w, h):
            return

        try:
            tools.reshape(m, event, *new)
        except ValueError:
            return

        self.event_drag['moved'] = True
        self.dirty = True
        self.status.set(_('Размер события: {0}×{1} клеток.').format(str(new[2]), str(new[3])))
        self.invalidate()

    def snap_edges(self, event, corner):
        from engine.areas import grow as area_grow
        g = list(area_grow(event))
        sides = (0 if corner[1] == 'l' else 2, 1 if corner[0] == 't' else 3)
        if not any((g[i] for i in sides)):
            return
        for i in sides:
            g[i] = 0
        if any(g):
            event['grow'] = g
        else:
            event.pop('grow', None)
        self.event_drag['moved'] = True
        self.dirty = True
        self.invalidate()

    def resize_free(self, event, x, y, corner):
        from engine.areas import bounds as cell_box, grow as area_grow
        m = self.world.map
        t = m['tile_size']
        left, top, w, h = cell_box(event)
        g = list(area_grow(event))
        px = min(max(x / t, 0.0), float(m['width']))
        py = min(max(y / t, 0.0), float(m['height']))
        if corner[1] == 'l':
            g[0] = round(left - px, 2)
        else:
            g[2] = round(px - (left + w), 2)
        if corner[0] == 't':
            g[1] = round(top - py, 2)
        else:
            g[3] = round(py - (top + h), 2)
        if w + g[0] + g[2] < 0.1 or h + g[1] + g[3] < 0.1:
            return
        if tuple(g) == tuple(area_grow(event)):
            return
        if any(g):
            event['grow'] = g
        else:
            event.pop('grow', None)
        self.event_drag['moved'] = True
        self.dirty = True
        self.status.set(_('Рамка события: %.2f×%.2f клетки (свободно).') % (w + g[0] + g[2], h + g[1] + g[3]))
        self.invalidate()

    def fit(self):
        from editor.navigation import fit
        fit(self)

    def wheel(self, e):
        from editor.navigation import wheel
        wheel(self, e)

    def locate(self, e):
        x = e.x / self.zoom + self.cx
        y = e.y / self.zoom + self.cy
        t = self.world.map['tile_size']
        cx = math.floor(x / t)
        cy = math.floor(y / t)

        for event in sorted(self.world.map['events'], key=lambda ev: ev['y'], reverse=True):
            pg = active_page(
                event,
                self.world.flags,
                self.world.self_flags,
                self.world.map_id + ':' + event['id']
            ) or (event['pages'][0] if event['pages'] else None)

            if not pg:
                continue

            sprite, anchor = self.scene.resources.sprite(pg['profile'], pg['direction'], pg['frame'])

            if sprite is not None:
                ex = (event['x'] + 0.5) * t - anchor[0]
                ey = (event['y'] + 0.85) * t - anchor[1]

                if ex <= x < ex + sprite.width and ey <= y < ey + sprite.height:
                    return (event['x'], event['y'])

        for event in self.world.map['events']:
            left, top, ew, eh = area_bounds(event)

            if (ew > 1 or eh > 1) and left <= cx < left + ew and (top <= cy < top + eh):
                return (event['x'], event['y'])

        return (cx, cy)

    def open_event(self, e):
        if self.playing or self.job:
            return

        if self.tool.get() == 'object':
            from editor.object_tools import find
            from editor.objects_ui import properties
            o = find(self, e.x / self.zoom + self.cx, e.y / self.zoom + self.cy)

            if o is not None:
                self.selected_object = o['id']
                properties(self, o)
                self.invalidate()

            return

        if self.tool.get() != 'event':
            return

        cx, cy = self.locate(e)

        if 0 <= cx < self.world.map['width'] and 0 <= cy < self.world.map['height']:
            edit_event(self, cx, cy)
            self.invalidate()

    def paint(self, e, erase, drag):
        self.canvas.focus_set()

        if self.playing or self.job:
            return

        x = e.x / self.zoom + self.cx
        y = e.y / self.zoom + self.cy
        m = self.world.map
        t = m['tile_size']
        cx = math.floor(x / t)
        cy = math.floor(y / t)

        if self.tool.get() == 'event':
            if erase:
                return

            if not drag:
                corner = self.hit_handle(e)

                if corner:
                    self.event_drag = dict(
                        id=self.selected,
                        mode='resize',
                        corner=corner,
                        moved=False
                    )
                    self.status.set(_('Тяните голубой квадрат, чтобы изменить размер события. С зажатым Ctrl — свободно, не по клеткам.'))
                    return

                raw = (cx, cy)
                cx, cy = self.locate(e)
                self.selected = next(
                    (ev['id'] for ev in m['events'] if (ev['x'], ev['y']) == (cx, cy)),
                    None
                )
                self.event_drag = None

                if self.selected:
                    self.event_drag = dict(
                        id=self.selected,
                        dx=cx - raw[0],
                        dy=cy - raw[1],
                        moved=False
                    )

                self.status.set(
                    _('Выбрано: {0}. Тяните — переместить, голубые квадраты — размер, двойной щелчок — редактор.').format(self.selected or _('пустая клетка'))
                )
                self.invalidate()

            elif self.event_drag:
                if self.event_drag.get('mode') == 'resize':
                    self.event_drag['free'] = bool(e.state & 4)
                    self.resize_event(x, y)
                else:
                    self.drag_event(x, y)

            return

        if self.tool.get() == 'object':
            from editor.object_tools import paint as paint_object
            paint_object(self, x, y, erase, drag)
            return

        if not (0 <= cx < m['width'] and 0 <= cy < m['height']):
            return

        if self.tool.get() == 'edge_free':
            from editor.free_edges import paint_free
            paint_free(self, x, y, erase)
            return

        if self.tool.get() == 'edge':
            from editor.passage_ui import paint
            paint(self, cx, cy, erase)
            return

        if self.tool.get() == 'door':
            if not drag and (not erase):
                from editor.door_ui import create
                create(self, cx, cy)
            return

        if self.tool.get() == 'lever':
            if not drag and (not erase):
                lever(self, cx, cy)
            return

        if self.tool.get() == 'choice':
            if not drag and (not erase):
                from editor.templates import dialogue_choice
                dialogue_choice(self, cx, cy)
            return

        if self.tool.get() == 'spawn' and (not erase):
            m['spawn'] = [x, y]
            self.world.player = Player([x, y])
        else:
            cell = [cx, cy]

            if not erase and self.tool.get() == 'block':
                if cell not in m['blocked']:
                    m['blocked'].append(cell)
            elif cell in m['blocked']:
                m['blocked'].remove(cell)

        self.dirty = True
        self.invalidate()

    def delete_selected(self):
        if self.playing:
            return

        if self.tool.get() == 'object':
            from editor.objects_ui import delete_selected
            delete_selected(self)
            return

        event = next(
            (e for e in self.world.map['events'] if e['id'] == self.selected),
            None
        )

        if not event:
            messagebox.showinfo(
                _('Удаление'),
                _('Выберите событие одним щелчком инструментом «Событие / выбор».'),
                parent=self.window
            )
            return

        if messagebox.askyesno(
            _('Удалить'),
            _('Удалить {0}?').format(event.get('name', event['id'])),
            parent=self.window
        ):
            self.world.map['events'].remove(event)
            self.selected = None
            self.dirty = True
            self.invalidate()

    def show_log(self):
        from editor.log_ui import show
        show(self)

    def tick(self):
        from editor.frame_loop import tick
        tick(self)

    def run(self):
        self.window.after(100, self.tick)
        self.window.mainloop()
