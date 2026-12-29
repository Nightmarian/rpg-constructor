import os
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from support.i18n import _

AUDIO = [(_('Музыка'), '*.mp3 *.ogg *.wav *.flac *.m4a'), (_('Все файлы'), '*.*')]


def same_file(a, b):
    return bool(a) and bool(b) and os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def show(a):
    maps = a.project['maps']
    key = a.world.map_id
    m = a.world.map
    win = tk.Toplevel(a.window)
    win.title(_('Музыка локации «{0}»').format(key))
    win.transient(a.window)
    win.resizable(False, False)
    mode = tk.StringVar(value='stop' if m.get('music_stop') else ('file' if m.get('music') else 'keep'))
    path = tk.StringVar(value=m.get('music', '') or '')
    frame = ttk.Frame(win, padding=12)
    frame.pack(fill='both', expand=True)
    ttk.Radiobutton(frame, text=_('Не менять (продолжает играть то, что играло)'), variable=mode, value='keep').grid(row=0, column=0, columnspan=3, sticky='w', pady=2)
    ttk.Radiobutton(frame, text=_('Играть файл:'), variable=mode, value='file').grid(row=1, column=0, sticky='w', pady=2)
    entry = ttk.Entry(frame, textvariable=path, width=52)
    entry.grid(row=1, column=1, padx=6, pady=2)
    hint = tk.StringVar()

    def refresh_hint(*_ignored):
        current = path.get().strip()
        others = [name for name, other in maps.items() if name != key and same_file(current, other.get('music', ''))]
        hint.set(_('Эта же музыка у локаций: {0} - при переходах между ними она не прерывается.').format(', '.join(others)) if others and mode.get() == 'file' else '')

    def pick():
        start = os.path.dirname(path.get()) if path.get() else str(a.root)
        chosen = filedialog.askopenfilename(parent=win, title=_('Музыка локации'), initialdir=start, filetypes=AUDIO)
        if chosen:
            path.set(str(Path(chosen).resolve()))
            mode.set('file')

    ttk.Button(frame, text=_('Выбрать…'), command=pick).grid(row=1, column=2, pady=2)
    ttk.Radiobutton(frame, text=_('Тишина (музыка плавно затихнет)'), variable=mode, value='stop').grid(row=2, column=0, columnspan=3, sticky='w', pady=2)
    ttk.Label(frame, textvariable=hint, wraplength=520, foreground='#2f6f9f').grid(row=3, column=0, columnspan=3, sticky='w', pady=(8, 2))
    fades = ttk.LabelFrame(frame, text=_('Плавность смены музыки (для всей игры)'), padding=8)
    fades.grid(row=5, column=0, columnspan=3, sticky='we', pady=(10, 0))
    fade_out = tk.StringVar(value=str(a.project.get('music_fade_out', 1.2)))
    fade_in = tk.StringVar(value=str(a.project.get('music_fade_in', 0.5)))
    ttk.Label(fades, text=_('Прежняя музыка затихает, сек:')).grid(row=0, column=0, sticky='w', pady=2)
    tk.Spinbox(fades, from_=0.0, to=10.0, increment=0.1, width=6, textvariable=fade_out, format='%.1f').grid(row=0, column=1, padx=8)
    ttk.Label(fades, text=_('Новая музыка нарастает, сек:')).grid(row=1, column=0, sticky='w', pady=2)
    tk.Spinbox(fades, from_=0.0, to=10.0, increment=0.1, width=6, textvariable=fade_in, format='%.1f').grid(row=1, column=1, padx=8)
    ttk.Label(fades, text=_('0 - без плавности. Прежняя затихает, потом сразу начинается новая.'), foreground='#666666').grid(row=2, column=0, columnspan=2, sticky='w', pady=(4, 0))
    path.trace_add('write', refresh_hint)
    mode.trace_add('write', refresh_hint)
    refresh_hint()

    def save():
        try:
            out_value = float(fade_out.get().replace(',', '.'))
            in_value = float(fade_in.get().replace(',', '.'))
            if not (0 <= out_value <= 10 and 0 <= in_value <= 10):
                raise ValueError
        except ValueError:
            messagebox.showerror(_('Музыка'), _('Плавность - число секунд от 0 до 10.'), parent=win)
            return
        choice = mode.get()
        file = path.get().strip()
        if choice == 'file':
            if not file or not os.path.isfile(file):
                messagebox.showerror(_('Музыка'), _('Выберите существующий файл.'), parent=win)
                return
            m['music'] = str(Path(file).resolve())
            m.pop('music_stop', None)
        elif choice == 'stop':
            m.pop('music', None)
            m['music_stop'] = True
        else:
            m.pop('music', None)
            m.pop('music_stop', None)
        a.project['music_fade_out'] = round(out_value, 2)
        a.project['music_fade_in'] = round(in_value, 2)
        a.dirty = True
        a.status.set(_('Музыка локации «{0}»: {1}').format(key, {'file': os.path.basename(file), 'stop': _('тишина'), 'keep': _('не менять')}[choice]))
        win.destroy()

    buttons = ttk.Frame(frame)
    buttons.grid(row=6, column=0, columnspan=3, sticky='e', pady=(10, 0))
    ttk.Button(buttons, text=_('Готово'), command=save).pack(side='left', padx=4)
    ttk.Button(buttons, text=_('Отмена'), command=win.destroy).pack(side='left', padx=4)
    win.bind('<Escape>', lambda e: win.destroy())
    win.grab_set()
    win.focus_set()
    a.window.wait_window(win)
