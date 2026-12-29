import tkinter as tk
from tkinter import ttk, font as tkfont
from editor.theme_preferences import load_theme, save_theme
from editor.theme_colors import PALETTES, THEME_TITLES
from editor.dropdown import Dropdown
from support.i18n import _

class ThemeManager:

    def __init__(self, a):
        self.a = a
        self.root = a.window
        self.path = a.root / 'editor_settings.json'
        self.style = ttk.Style(self.root)
        self.choice = tk.StringVar(self.root, value=load_theme(self.path))

    def install(self):
        menu = self.root.nametowidget(self.root.cget('menu'))
        view = getattr(self.a, 'view_menu', None)
        for i in range(0 if view is not None else (menu.index('end') or 0) + 1):
            try:
                if menu.entrycget(i, 'label') == _('Вид'):
                    view = self.root.nametowidget(menu.entrycget(i, 'menu'))
                    break
            except tk.TclError:
                continue
        if view is not None:
            view.add_separator()
            view.add_command(label=_('Тема:'), state='disabled')
            for value, title in THEME_TITLES:
                view.add_radiobutton(label='   ' + title, value=value, variable=self.choice, command=self.change)
        self.build_bar(menu)
        self.root.bind_all('<Map>', self.mapped, add='+')
        self.apply()

    def mapped(self, event):
        widget = event.widget
        if getattr(widget, 'no_theme', False):
            return
        if isinstance(widget, tk.Toplevel):
            self.root.after_idle(lambda: (self.apply_window(widget), self.titlebar(widget)) if widget.winfo_exists() else None)
        elif isinstance(widget, (tk.Text, tk.Listbox, tk.Entry, tk.Spinbox)) and hasattr(self, 'colors'):
            self.apply_window(widget)

    def change(self):
        try:
            save_theme(self.path, self.choice.get())
        except OSError:
            self.a.log.exception('Cannot save editor theme')
        self.apply()
        self.a.invalidate()

    def apply(self):
        p = PALETTES[self.choice.get()]
        self.colors = p
        self.style.theme_use('clam')
        self.style.configure('.', background=p['bg'], foreground=p['fg'])
        for name in ('TFrame', 'TLabel', 'TLabelframe', 'TLabelframe.Label', 'TCheckbutton', 'TRadiobutton'):
            self.style.configure(name, background=p['bg'], foreground=p['fg'])
        foreground = [('disabled', p['muted']), ('pressed', p['fg']), ('active', p['fg']), ('!disabled', p['fg'])]
        self.style.configure('TButton', background=p['button'], foreground=p['fg'], padding=(6, 4))
        self.style.map('TButton', background=[('disabled', p['disabled_bg']), ('pressed', p['pressed']), ('active', p['hover']), ('!disabled', p['button'])], foreground=foreground)
        for name in ('TCheckbutton', 'TRadiobutton'):
            self.style.map(name, foreground=foreground, background=[('active', p['bg']), ('!disabled', p['bg'])], indicatorcolor=[('selected', p['select']), ('!selected', p['field'])])
        for name in ('TEntry', 'TCombobox', 'TSpinbox'):
            self.style.configure(name, fieldbackground=p['field'], background=p['button'], foreground=p['fg'], insertcolor=p['fg'])
            self.style.map(name, fieldbackground=[('disabled', p['disabled_bg']), ('readonly', p['field']), ('!disabled', p['field'])], foreground=foreground, selectbackground=[('!disabled', p['select'])], selectforeground=[('!disabled', p['selected'])])
        self.style.configure('Treeview', background=p['panel'], fieldbackground=p['panel'], foreground=p['fg'])
        self.style.map('Treeview', background=[('selected', p['select'])], foreground=[('selected', p['selected'])])
        self.style.configure('Events.Treeview', rowheight=54)
        rowheight = max(34, tkfont.Font(root=self.root, font=('Segoe UI', 10)).metrics('linespace') + 10)
        self.style.configure('Commands.Treeview', rowheight=rowheight, font=('Segoe UI', 10))
        self.style.configure('TNotebook', background=p['bg'])
        self.style.configure('TNotebook.Tab', background=p['button'], foreground=p['fg'])
        self.style.map('TNotebook.Tab', background=[('selected', p['select']), ('active', p['hover'])], foreground=[('disabled', p['muted']), ('selected', p['selected']), ('active', p['fg'])])
        for name in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
            self.style.configure(name, background=p['button'], troughcolor=p['field'], arrowcolor=p['fg'])
            self.style.map(name, background=[('pressed', p['pressed']), ('active', p['hover'])], arrowcolor=[('active', p['fg']), ('!disabled', p['fg'])])
        for option, color in [('background', p['field']), ('foreground', p['fg']), ('selectBackground', p['select']), ('selectForeground', p['selected'])]:
            self.root.option_add('*TCombobox*Listbox.' + option, color)
        self.apply_accent(p)
        self.apply_arrows(p)
        self.apply_window(self.root)
        self.recolor_bar(p)
        self.titlebar(self.root)

    def build_bar(self, menu):
        """Свой ряд меню: родное меню Windows всегда белое и не слушается темы."""
        self.bar = None
        self.labels = []
        self.inside = None
        self.dropdown = Dropdown(self.root, lambda: self.colors, self.a.log, self.release)
        bar = None
        try:
            items = []
            for i in range((menu.index('end') or 0) + 1):
                try:
                    items.append((menu.entrycget(i, 'label'), self.root.nametowidget(menu.entrycget(i, 'menu'))))
                except tk.TclError:
                    continue
            if not items:
                return
            bar = tk.Frame(self.root, bd=0, highlightthickness=0)
            slaves = self.root.pack_slaves()
            if slaves:
                bar.pack(side='top', fill='x', before=slaves[0])
            else:
                bar.pack(side='top', fill='x')
            for label, sub in items:
                item = tk.Label(bar, text=label, padx=11, pady=5, cursor='hand2')
                item.pack(side='left')
                item.bind('<Button-1>', lambda e, w=item, m=sub: self.click(w, m))
                item.bind('<Enter>', lambda e, w=item, m=sub: self.enter(w, m))
                item.bind('<Leave>', lambda e, w=item: self.leave(w))
                self.labels.append(item)
            self.root.config(menu='')
            self.bar = bar
            self.dropdown.safe = list(self.labels)
        except Exception:
            self.a.log.exception('Custom menu bar failed')
            self.labels = []
            if bar is not None:
                try:
                    bar.destroy()
                except tk.TclError:
                    pass

    def click(self, widget, menu):
        if not (self.dropdown.is_open() and self.dropdown.owner is widget):
            self.open_menu(widget, menu)

    def enter(self, widget, menu):
        self.hover(widget, True)
        self.inside = widget

        def later():
            if self.inside is widget and not (self.dropdown.is_open() and self.dropdown.owner is widget):
                self.open_menu(widget, menu)
        self.root.after(1 if self.dropdown.is_open() else 140, later)

    def leave(self, widget):
        if self.inside is widget:
            self.inside = None
        if not (self.dropdown.is_open() and self.dropdown.owner is widget):
            self.hover(widget, False)

    def open_menu(self, widget, menu):
        if self.dropdown.show(widget, menu):
            for item in self.labels:
                self.hover(item, item is widget)
            return
        try:
            menu.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())
        finally:
            menu.grab_release()

    def release(self):
        for item in self.labels:
            self.hover(item, False)

    def apply_arrows(self, p):
        for name in ('TCombobox', 'TSpinbox', 'TMenubutton'):
            self.style.configure(name, arrowcolor=p['fg'])
            self.style.map(name, arrowcolor=[('disabled', p['muted']), ('!disabled', p['fg'])])

    def hover(self, widget, inside):
        try:
            p = self.colors
            widget.configure(background=p['hover'] if inside else p['panel'])
        except tk.TclError:
            pass

    def recolor_bar(self, p):
        if getattr(self, 'bar', None) is None:
            return
        try:
            self.bar.configure(background=p['panel'])
            for item in self.labels:
                item.configure(background=p['panel'], foreground=p['fg'])
        except tk.TclError:
            pass

    def titlebar(self, window):
        """Окрашивает заголовок окна в цвет темы (Windows 11 полностью, Windows 10 — тёмный/светлый)."""
        import sys
        if sys.platform != 'win32':
            return
        try:
            import ctypes
            from ctypes import wintypes
            from editor.theme_colors import colorref, is_dark
            p = self.colors
            window.update_idletasks()
            user32 = ctypes.windll.user32
            user32.GetParent.restype = wintypes.HWND
            user32.GetParent.argtypes = [wintypes.HWND]
            hwnd = user32.GetParent(window.winfo_id()) or window.winfo_id()
            dwm = ctypes.windll.dwmapi
            dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

            def put(attribute, value):
                number = ctypes.c_int(value)
                dwm.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(number), ctypes.sizeof(number))
            put(20, 1 if is_dark(p['panel']) else 0)
            put(34, colorref(p.get('accent_dim', p['panel'])))
            put(35, colorref(p['panel']))
            put(36, colorref(p['fg']))
        except Exception:
            self.a.log.debug('Title bar colors are unavailable', exc_info=True)

    def apply_accent(self, p):
        style = self.style
        names = ('TButton', 'TEntry', 'TCombobox', 'TSpinbox', 'TLabelframe')
        options = ('bordercolor', 'lightcolor', 'darkcolor')
        if not hasattr(self, 'base_style'):
            self.base_style = {n: {o: style.lookup(n, o) for o in options} for n in names}
        accent = p.get('accent')
        for name in names:
            if accent:
                flat = p['button'] if name == 'TButton' else p['field']
                values = dict(bordercolor=p['accent_dim'], lightcolor=flat, darkcolor=flat)
            else:
                values = self.base_style[name]
            style.configure(name, **{k: v for k, v in values.items() if v})
        style.map('TButton', bordercolor=[('pressed', accent), ('active', accent)] if accent else [])
        for name in ('TEntry', 'TCombobox', 'TSpinbox'):
            style.map(name, bordercolor=[('focus', accent)] if accent else [])

    def apply_window(self, window):
        p = self.colors

        def paint(widget):
            try:
                if isinstance(widget, (tk.Tk, tk.Toplevel)):
                    widget.configure(background=p['bg'])
                elif isinstance(widget, (tk.Text, tk.Listbox)):
                    widget.configure(background=p['field'], foreground=p['fg'], selectbackground=p['select'], selectforeground=p['selected'])
                    if isinstance(widget, tk.Text):
                        widget.configure(insertbackground=p['fg'])
                elif isinstance(widget, (tk.Entry, tk.Spinbox)):
                    widget.configure(background=p['field'], foreground=p['fg'], insertbackground=p['fg'], selectbackground=p['select'], selectforeground=p['selected'])
                elif isinstance(widget, (tk.Checkbutton, tk.Radiobutton)):
                    widget.configure(background=p['bg'], foreground=p['fg'], activebackground=p['hover'], activeforeground=p['fg'], selectcolor=p['field'])
                elif isinstance(widget, tk.Button):
                    widget.configure(background=p['button'], foreground=p['fg'], activebackground=p['hover'], activeforeground=p['fg'])
                elif isinstance(widget, (tk.Frame, tk.LabelFrame, tk.Label)):
                    widget.configure(background=p['bg'])
                    if isinstance(widget, (tk.LabelFrame, tk.Label)):
                        widget.configure(foreground=p['fg'])
                elif isinstance(widget, tk.Canvas):
                    widget.configure(background=p['bg'])
                elif isinstance(widget, tk.Menu):
                    widget.configure(background=p['panel'], foreground=p['fg'], activebackground=p['select'], activeforeground=p['selected'])
                if isinstance(widget, ttk.Treeview):
                    for tag, opts in [('even', dict(background=p['stripe'], foreground=p['fg'])), ('odd', dict(background=p['panel'], foreground=p['fg'])), ('branch', dict(background=p['branch'], foreground=p['branch_fg'])), ('note', dict(foreground=p['note']))]:
                        widget.tag_configure(tag, **opts)
                for child in widget.winfo_children():
                    paint(child)
            except tk.TclError:
                self.a.log.debug('Theme widget disappeared: %s', widget)
        paint(window)
