import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

from editor.modal import wait


def mb(size):
    return '%.1f МБ' % (size / 1048576)


def show(a):
    from engine import game_export as ge
    from project import storage
    bases = [a.path.parent if getattr(a, 'path', None) else None, a.root]
    summary = ge.plan(a.project, bases)
    vlc = ge.find_vlc()
    frozen = bool(getattr(sys, 'frozen', False))
    w = tk.Toplevel(a.window)
    w.title('Экспорт игры')
    w.resizable(False, False)
    w.transient(a.window)
    body = ttk.Frame(w, padding=12)
    body.pack(fill='both', expand=True)
    default = a.project.get('title') or (a.path.stem if getattr(a, 'path', None) else '') or 'Моя игра'
    title = tk.StringVar(value=default)
    folder = tk.StringVar(value=getattr(a, 'export_dir', None) or str(Path(a.root) / 'exports'))
    full = tk.BooleanVar(value=False)
    with_vlc = tk.BooleanVar(value=bool(summary['videos'] and vlc))
    ttk.Label(body, text='Название игры (имя папки и exe)').grid(row=0, column=0, sticky='w')
    ttk.Entry(body, textvariable=title, width=46).grid(row=1, column=0, columnspan=2, sticky='we', pady=(0, 8))
    ttk.Label(body, text='Куда сохранить').grid(row=2, column=0, sticky='w')
    ttk.Entry(body, textvariable=folder, width=46).grid(row=3, column=0, sticky='we', pady=(0, 8))

    def pick():
        chosen = filedialog.askdirectory(parent=w, initialdir=folder.get() if os.path.isdir(folder.get()) else None)
        if chosen:
            folder.set(chosen)
    ttk.Button(body, text='Выбрать…', command=pick).grid(row=3, column=1, padx=(6, 0), pady=(0, 8))
    icon = tk.StringVar(value=getattr(a, 'export_icon', '') or '')
    ttk.Label(body, text='Иконка игры (png, ico, jpg; необязательно)').grid(row=4, column=0, sticky='w')
    ttk.Entry(body, textvariable=icon, width=46).grid(row=5, column=0, sticky='we', pady=(0, 8))

    def pick_icon():
        chosen = filedialog.askopenfilename(parent=w, title='Иконка игры', filetypes=[('Изображения', '*.png *.ico *.jpg *.jpeg *.bmp *.webp'), ('Все файлы', '*.*')])
        if chosen:
            icon.set(chosen)
    ttk.Button(body, text='Выбрать…', command=pick_icon).grid(row=5, column=1, padx=(6, 0), pady=(0, 8))
    ttk.Checkbutton(body, text='Запускать сразу в полном экране', variable=full).grid(row=6, column=0, columnspan=2, sticky='w')
    if summary['videos']:
        text = 'Положить рядом VLC для видео (скопируется установленный, много места)' if vlc else 'В игре есть видео, но VLC на этом компьютере не найден'
        check = ttk.Checkbutton(body, text=text, variable=with_vlc)
        check.grid(row=7, column=0, columnspan=2, sticky='w')
        if not vlc:
            check.state(['disabled'])
    info = 'Файлов с графикой, звуком и видео: %d (%s).' % (len(summary['files']), mb(summary['size']))
    if summary['missing']:
        info += '\nНе найдено файлов: %d (они не попадут в игру).' % len(summary['missing'])
    if ge.find_player() is not None:
        info += '\nБудет использован лёгкий плеер RPG-Player.exe.'
    elif frozen:
        info += '\nЛёгкий плеер RPG-Player.exe не найден: в игру попадёт копия редактора (больше по размеру).'
    if not frozen and ge.find_player() is None:
        info += '\nРедактор запущен из Python: будет создана папка с данными и «Запустить (тест).bat». Готовый exe делается из exe-версии редактора.'
    ttk.Label(body, text=info, wraplength=420, justify='left').grid(row=8, column=0, columnspan=2, sticky='w', pady=(10, 4))
    bar = ttk.Progressbar(body, maximum=100)
    bar.grid(row=9, column=0, columnspan=2, sticky='we', pady=(6, 2))
    status = tk.StringVar(value='')
    ttk.Label(body, textvariable=status, wraplength=420).grid(row=10, column=0, columnspan=2, sticky='w')
    buttons = ttk.Frame(body)
    buttons.grid(row=11, column=0, columnspan=2, sticky='e', pady=(10, 0))
    events = queue.Queue()
    state = {'busy': False}

    def worker(out, name, include, fullscreen, icon_file):
        try:
            report = ge.export_game(a.project, out, name, project_dir=bases[0], resources_root=a.root, include_vlc=include, loader=lambda p: storage.load(p, a.root), progress=lambda d, t, s: events.put(('progress', (d, t, s))), log=a.log, start_fullscreen=fullscreen, editor_version=getattr(a, 'version', ''), icon=icon_file)
            events.put(('done', report))
        except Exception as exc:
            a.log.exception('Game export')
            events.put(('error', str(exc)))

    def poll():
        try:
            while True:
                kind, value = events.get_nowait()
                if kind == 'progress':
                    done, total, text = value
                    bar['value'] = 100 * done / max(1, total)
                    status.set(text)
                elif kind == 'done':
                    finish(value)
                    return
                else:
                    state['busy'] = False
                    go.state(['!disabled'])
                    messagebox.showerror('Экспорт игры', value, parent=w)
                    return
        except queue.Empty:
            pass
        w.after(100, poll)

    def finish(report):
        state['busy'] = False
        a.export_dir = str(Path(report['folder']).parent)
        if a.project.get('game_id') != report['game_id']:
            a.project['game_id'] = report['game_id']
            a.dirty = True
        lines = ['Игра экспортирована:', str(report['folder']), '', 'Файлов: %d (%s)' % (report['files'], mb(report['size']))]
        if report.get('light'):
            lines.append('Плеер: лёгкий RPG-Player.')
        if report.get('icon_error'):
            lines.append('Иконка не применена: ' + report['icon_error'])
        elif report.get('icon_window'):
            lines.append('Иконка: окно игры' + (' и файл exe.' if report.get('icon_exe') else '; файл exe оставлен со значком по умолчанию.'))
        if report['exe'] is None:
            lines.append('Это тестовый экспорт: exe появится при экспорте из exe-версии редактора.')
        if report['videos']:
            lines.append('VLC: ' + report['vlc'])
        if report['missing']:
            lines.append('Не найдены файлы: ' + ', '.join(os.path.basename(m) for m in report['missing'][:8]))
        lines.append('')
        lines.append('Открыть папку?')
        if messagebox.askyesno('Экспорт игры', '\n'.join(lines), parent=w):
            try:
                os.startfile(str(report['folder']))
            except Exception:
                pass
        w.destroy()

    def start():
        name = title.get().strip()
        out = folder.get().strip()
        if not name or not out:
            messagebox.showerror('Экспорт игры', 'Укажите название и папку.', parent=w)
            return
        try:
            Path(out).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror('Экспорт игры', 'Не удалось создать папку: ' + str(exc), parent=w)
            return
        icon_file = icon.get().strip()
        if icon_file and not os.path.isfile(icon_file):
            messagebox.showerror('Экспорт игры', 'Файл иконки не найден.', parent=w)
            return
        a.export_icon = icon_file
        state['busy'] = True
        go.state(['disabled'])
        status.set('Начинаю…')
        threading.Thread(target=worker, args=(out, name, bool(with_vlc.get()), bool(full.get()), icon_file or None), daemon=True).start()
        w.after(100, poll)

    def close():
        if not state['busy']:
            w.destroy()
    go = ttk.Button(buttons, text='Экспортировать', command=start)
    go.pack(side='right', padx=4)
    ttk.Button(buttons, text='Закрыть', command=close).pack(side='right', padx=4)
    w.protocol('WM_DELETE_WINDOW', close)
    wait(a, w)
