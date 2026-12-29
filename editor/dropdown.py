import tkinter as tk


class Dropdown:
    """Выпадающее меню из обычных виджетов: слушается темы, открывается наведением, подменю тоже."""

    OPEN_DELAY = 180
    CLOSE_DELAY = 150

    def __init__(self, root, colors, log, on_close=None):
        self.root = root
        self.colors = colors
        self.log = log
        self.on_close = on_close
        self.levels = []
        self.active = {}
        self.pending = None
        self.owner = None
        self.safe = []
        root.bind('<Deactivate>', lambda e: self.close(), add='+')
        root.bind('<Escape>', lambda e: self.close(), add='+')
        root.bind_all('<Button-1>', self.outside, add='+')

    @property
    def top(self):
        return self.levels[0] if self.levels else None

    def is_open(self):
        try:
            return bool(self.levels) and bool(self.levels[0].winfo_exists())
        except tk.TclError:
            return False

    def destroy_tops(self, tops):
        for top in reversed(tops):
            try:
                top.destroy()
            except tk.TclError:
                pass

    def cancel(self):
        if self.pending is not None:
            try:
                self.root.after_cancel(self.pending)
            except tk.TclError:
                pass
            self.pending = None

    def schedule(self, delay, action):
        self.cancel()
        self.pending = self.root.after(delay, lambda: self.run(action))

    def run(self, action):
        self.pending = None
        if not self.is_open():
            return
        try:
            action()
        except tk.TclError:
            pass

    def close(self):
        self.cancel()
        levels, self.levels = self.levels, []
        self.owner = None
        self.active = {}
        self.destroy_tops(levels)
        if levels and self.on_close is not None:
            self.on_close()

    def close_below(self, level):
        extra = self.levels[level + 1:]
        del self.levels[level + 1:]
        self.destroy_tops(extra)
        for key in [k for k in self.active if k >= level]:
            repaint = self.active.pop(key)[1]
            if repaint is not None:
                try:
                    repaint()
                except tk.TclError:
                    pass

    def inside(self, widget):
        name = str(widget)
        for top in self.levels:
            base = str(top)
            if name == base or name.startswith(base + '.'):
                return True
        return widget in self.safe

    def outside(self, event):
        if not self.is_open():
            return
        if self.inside(event.widget):
            return
        self.close()

    def entries(self, menu):
        result = []
        last = menu.index('end')
        if last is None:
            return result
        for i in range(last + 1):
            kind = menu.type(i)
            if kind == 'tearoff':
                continue
            if kind == 'separator':
                result.append((i, kind, '', 'normal', ''))
                continue
            label = menu.entrycget(i, 'label')
            state = str(menu.entrycget(i, 'state'))
            mark = ''
            try:
                if kind == 'checkbutton':
                    current = menu.getvar(str(menu.entrycget(i, 'variable')))
                    mark = '✓' if str(current) == str(menu.entrycget(i, 'onvalue')) else ''
                elif kind == 'radiobutton':
                    current = menu.getvar(str(menu.entrycget(i, 'variable')))
                    mark = '●' if str(current) == str(menu.entrycget(i, 'value')) else ''
                elif kind == 'cascade':
                    mark = '▸'
            except tk.TclError:
                mark = ''
            result.append((i, kind, label, state, mark))
        return result

    def build(self, menu, level):
        p = self.colors()
        items = self.entries(menu)
        top = tk.Toplevel(self.root)
        try:
            top.no_theme = True
            top.overrideredirect(True)
            top.configure(background=p.get('accent_dim', p['muted']))
            body = tk.Frame(top, background=p['panel'], bd=0)
            body.pack(padx=1, pady=1)
            for i, kind, label, state, mark in items:
                if kind == 'separator':
                    tk.Frame(body, height=1, background=p['muted']).pack(fill='x', pady=3, padx=6)
                    continue
                self.row(body, menu, p, i, kind, label, state, mark, level)
            top.update_idletasks()
        except Exception:
            self.destroy_tops([top])
            raise
        return top

    def place(self, top, x, y):
        top.geometry('+%d+%d' % (max(0, x), max(0, y)))
        top.lift()

    def show(self, widget, menu):
        self.close()
        top = None
        try:
            top = self.build(menu, 0)
            width = top.winfo_reqwidth()
            x = min(widget.winfo_rootx(), top.winfo_screenwidth() - width - 4)
            y = widget.winfo_rooty() + widget.winfo_height()
            self.place(top, x, y)
            self.levels = [top]
            self.owner = widget
            return True
        except Exception:
            self.log.exception('Dropdown menu failed')
            if top is not None:
                self.destroy_tops([top])
            self.close()
            return False

    def open_child(self, menu, index, anchor, level, repaint=None):
        if not self.is_open():
            return False
        current = self.active.get(level)
        if current is not None and current[0] is anchor and len(self.levels) > level + 1:
            return True
        self.close_below(level)
        top = None
        try:
            sub = self.root.nametowidget(str(menu.entrycget(index, 'menu')))
            top = self.build(sub, level + 1)
            width, height = top.winfo_reqwidth(), top.winfo_reqheight()
            screen_w, screen_h = top.winfo_screenwidth(), top.winfo_screenheight()
            x = anchor.winfo_rootx() + anchor.winfo_width() - 2
            if x + width > screen_w - 4:
                x = anchor.winfo_rootx() - width + 2
            y = min(anchor.winfo_rooty() - 1, screen_h - height - 4)
            self.place(top, x, y)
            self.levels.append(top)
            self.active[level] = (anchor, repaint)
            return True
        except Exception:
            self.log.exception('Dropdown submenu failed')
            if top is not None:
                self.destroy_tops([top])
            return False

    def row(self, body, menu, p, i, kind, label, state, mark, level):
        disabled = state == 'disabled'
        base = p['panel']
        fg = p['muted'] if disabled else p['fg']
        frame = tk.Frame(body, background=base, bd=0)
        frame.pack(fill='x')
        left = tk.Label(frame, text=mark if kind != 'cascade' else '', width=2, background=base, foreground=p.get('accent', fg), anchor='center')
        text = tk.Label(frame, text=label, anchor='w', padx=4, pady=5, background=base, foreground=fg)
        right = tk.Label(frame, text=mark if kind == 'cascade' else '', width=2, background=base, foreground=fg)
        left.pack(side='left')
        right.pack(side='right')
        text.pack(side='left', fill='x', expand=True)
        parts = (frame, left, text, right)

        def paint(color):
            for part in parts:
                part.configure(background=color)

        def repaint():
            paint(base)

        def enter(event):
            if not disabled:
                paint(p['hover'])
            self.hovered(menu, i, 'plain' if disabled else kind, frame, level, repaint)

        def leave(event):
            current = self.active.get(level)
            if current is not None and current[0] is frame:
                return
            paint(base)

        for part in parts:
            part.bind('<Enter>', enter)
            if disabled:
                continue
            part.bind('<Leave>', leave)
            part.bind('<Button-1>', lambda e: self.choose(menu, i, kind, frame, level, repaint))

    def hovered(self, menu, index, kind, frame, level, repaint):
        if kind == 'cascade':
            current = self.active.get(level)
            if current is not None and current[0] is frame and len(self.levels) > level + 1:
                self.cancel()
                return
            self.schedule(self.OPEN_DELAY, lambda: self.open_child(menu, index, frame, level, repaint))
        elif len(self.levels) > level + 1:
            self.schedule(self.CLOSE_DELAY, lambda: self.close_below(level))
        else:
            self.cancel()

    def choose(self, menu, index, kind, frame, level, repaint=None):
        if kind == 'cascade':
            self.cancel()
            if self.open_child(menu, index, frame, level, repaint):
                return
            owner = self.owner
            self.close()
            sub = None
            try:
                sub = self.root.nametowidget(str(menu.entrycget(index, 'menu')))
                if owner is not None:
                    sub.tk_popup(owner.winfo_rootx(), owner.winfo_rooty() + owner.winfo_height())
            except tk.TclError:
                self.log.exception('Submenu popup failed')
            finally:
                if sub is not None:
                    try:
                        sub.grab_release()
                    except Exception:
                        pass
            return
        self.close()
        self.root.after_idle(lambda: menu.invoke(index))
