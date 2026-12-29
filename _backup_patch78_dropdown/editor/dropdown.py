import tkinter as tk


class Dropdown:
    """Выпадающее меню из обычных виджетов: слушается темы и открывается наведением."""

    def __init__(self, root, colors, log, on_close=None):
        self.root = root
        self.colors = colors
        self.log = log
        self.on_close = on_close
        self.top = None
        self.owner = None
        self.safe = []
        root.bind('<Deactivate>', lambda e: self.close(), add='+')
        root.bind('<Escape>', lambda e: self.close(), add='+')
        root.bind_all('<Button-1>', self.outside, add='+')

    def is_open(self):
        try:
            return self.top is not None and bool(self.top.winfo_exists())
        except tk.TclError:
            return False

    def close(self):
        top, self.top, self.owner = self.top, None, None
        if top is not None:
            try:
                top.destroy()
            except tk.TclError:
                pass
            if self.on_close is not None:
                self.on_close()

    def outside(self, event):
        if not self.is_open():
            return
        if str(event.widget).startswith(str(self.top)) or event.widget in self.safe:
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

    def show(self, widget, menu):
        self.close()
        try:
            p = self.colors()
            items = self.entries(menu)
            top = tk.Toplevel(self.root)
            top.no_theme = True
            top.overrideredirect(True)
            top.configure(background=p.get('accent_dim', p['muted']))
            body = tk.Frame(top, background=p['panel'], bd=0)
            body.pack(padx=1, pady=1)
            for i, kind, label, state, mark in items:
                if kind == 'separator':
                    tk.Frame(body, height=1, background=p['muted']).pack(fill='x', pady=3, padx=6)
                    continue
                self.row(body, menu, p, i, kind, label, state, mark)
            top.update_idletasks()
            width = top.winfo_reqwidth()
            x = min(widget.winfo_rootx(), top.winfo_screenwidth() - width - 4)
            y = widget.winfo_rooty() + widget.winfo_height()
            top.geometry('+%d+%d' % (max(0, x), y))
            top.lift()
            self.top = top
            self.owner = widget
            return True
        except Exception:
            self.log.exception('Dropdown menu failed')
            self.close()
            return False

    def row(self, body, menu, p, i, kind, label, state, mark):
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
        if disabled:
            return
        for part in parts:
            part.bind('<Enter>', lambda e: paint(p['hover']))
            part.bind('<Leave>', lambda e: paint(base))
            part.bind('<Button-1>', lambda e: self.choose(menu, i, kind))

    def choose(self, menu, index, kind):
        owner = self.owner
        self.close()
        if kind == 'cascade':
            try:
                sub = self.root.nametowidget(menu.entrycget(index, 'menu'))
                sub.tk_popup(owner.winfo_rootx(), owner.winfo_rooty() + owner.winfo_height())
            finally:
                try:
                    sub.grab_release()
                except Exception:
                    pass
            return
        self.root.after_idle(lambda: menu.invoke(index))
