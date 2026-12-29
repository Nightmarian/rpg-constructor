import importlib.util
import json
import tkinter as tk
from tkinter import ttk, messagebox
from support.i18n import _

FILE = 'render_settings.json'
FPS_VALUES = ['30', '45', '60', '90', '120', '144', '165', '240']
DEFAULTS = dict(backend='gpu', fps_mode='auto', fps_value=60, vsync=True, stats=False, ask=True, fullscreen=False)


def load(root):
    data = dict(DEFAULTS)
    try:
        data.update(json.loads((root / FILE).read_text(encoding='utf-8')))
    except Exception:
        pass
    if data['backend'] not in ('cpu', 'gpu'):
        data['backend'] = 'cpu'
    if data['fps_mode'] not in ('auto', 'fixed', 'unlimited'):
        data['fps_mode'] = 'auto'
    try:
        data['fps_value'] = max(10, min(1000, int(data['fps_value'])))
    except Exception:
        data['fps_value'] = 60
    return data


def save(root, data):
    (root / FILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def pygame_installed():
    try:
        return importlib.util.find_spec('pygame') is not None
    except Exception:
        return False


def cpu_fps(settings):
    if settings['fps_mode'] == 'fixed':
        return settings['fps_value']
    if settings['fps_mode'] == 'unlimited':
        return 0
    return 30


def show(a, start=True):
    settings = load(a.root)
    result = {'go': False}
    win = tk.Toplevel(a.window)
    win.title(_('Запуск игры') if start else _('Настройки игры'))
    win.resizable(False, False)
    win.transient(a.window)
    backend = tk.StringVar(value=settings['backend'])
    mode = tk.StringVar(value=settings['fps_mode'])
    value = tk.StringVar(value=str(settings['fps_value']))
    vsync = tk.BooleanVar(value=settings['vsync'])
    stats = tk.BooleanVar(value=settings['stats'])
    ask = tk.BooleanVar(value=settings['ask'])
    full = tk.BooleanVar(value=settings['fullscreen'])
    body = ttk.Frame(win, padding=12)
    body.pack(fill='both', expand=True)
    box = ttk.LabelFrame(body, text=_('Чем рисовать'), padding=8)
    box.pack(fill='x')
    ttk.Radiobutton(box, text=_('Процессор (Pillow) — обычный режим, совместимость'), variable=backend, value='cpu').pack(anchor='w')
    ttk.Radiobutton(box, text=_('Видеокарта (pygame-ce) — плавнее, опытный режим'), variable=backend, value='gpu').pack(anchor='w')
    ready = pygame_installed()
    ttk.Label(box, text='pygame-ce: ' + (_('установлен') if ready else _('не установлен (pip install pygame-ce)')), foreground='#2a7a2a' if ready else '#b03030').pack(anchor='w', padx=22)
    fps = ttk.LabelFrame(body, text=_('Кадров в секунду'), padding=8)
    fps.pack(fill='x', pady=8)
    ttk.Radiobutton(fps, text=_('По частоте экрана (видеокарта), 30 (процессор)'), variable=mode, value='auto').pack(anchor='w')
    row = ttk.Frame(fps)
    row.pack(anchor='w')
    ttk.Radiobutton(row, text=_('Фиксированно:'), variable=mode, value='fixed').pack(side='left')
    ttk.Combobox(row, textvariable=value, values=FPS_VALUES, width=6).pack(side='left', padx=6)
    ttk.Radiobutton(fps, text=_('Без ограничения'), variable=mode, value='unlimited').pack(anchor='w')
    ttk.Checkbutton(body, text=_('Вертикальная синхронизация (видеокарта)'), variable=vsync).pack(anchor='w')
    ttk.Checkbutton(body, text=_('Показывать счётчик кадров в углу окна (видеокарта, F3)'), variable=stats).pack(anchor='w')
    ttk.Checkbutton(body, text=_('Запускать в полном экране (F11 — переключить)'), variable=full).pack(anchor='w')
    ttk.Checkbutton(body, text=_('Спрашивать при каждом нажатии «Играть»'), variable=ask).pack(anchor='w', pady=(0, 8))

    def collect():
        try:
            number = max(10, min(1000, int(float(value.get().replace(',', '.')))))
        except ValueError:
            messagebox.showerror(_('Кадры'), _('Введите число кадров в секунду, например 60.'), parent=win)
            return None
        data = dict(backend=backend.get(), fps_mode=mode.get(), fps_value=number, vsync=bool(vsync.get()), stats=bool(stats.get()), ask=bool(ask.get()), fullscreen=bool(full.get()))
        return data

    def go():
        data = collect()
        if data is None:
            return
        save(a.root, data)
        result['go'] = start
        win.destroy()

    buttons = ttk.Frame(body)
    buttons.pack(fill='x')
    ttk.Button(buttons, text=_('Играть') if start else _('Сохранить'), command=go).pack(side='right', padx=4)
    ttk.Button(buttons, text=_('Отмена'), command=win.destroy).pack(side='right', padx=4)
    win.update_idletasks()
    win.geometry('+%d+%d' % (a.window.winfo_rootx() + 80, a.window.winfo_rooty() + 80))
    win.grab_set()
    win.focus_set()
    a.window.wait_window(win)
    return result['go']


def launch(a, settings):
    if settings['backend'] == 'gpu':
        old = getattr(a, 'gpu', None)
        if old is not None and old.running:
            return
        try:
            from engine.gpu_window import GpuGame
            a.gpu = GpuGame(a, settings)
            return
        except ImportError:
            a.log.exception('GPU window import')
            if not messagebox.askyesno(_('Видеокарта'), _('Не установлен pygame-ce (pip install pygame-ce в .venv).\n\nЗапустить игру на процессоре?'), parent=a.window):
                return
        except Exception:
            a.log.exception('GPU window')
            messagebox.showerror(_('Видеокарта'), _('Не удалось открыть окно. Смотри журнал.'), parent=a.window)
            return
    from editor.game_window import GameWindow
    GameWindow(a, fps=cpu_fps(settings), fullscreen=settings['fullscreen'])


def open_game(a):
    old = getattr(a, 'gpu', None)
    if old is not None and old.running:
        try:
            old.window.focus()
        except Exception:
            pass
        return
    settings = load(a.root)
    if settings['ask']:
        if not show(a, True):
            return
        settings = load(a.root)
    launch(a, settings)


def install(a):
    a.open_game = lambda: open_game(a)
