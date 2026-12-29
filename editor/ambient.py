"""Тихий фоновый плеер редактора: кнопки справа на панели. По умолчанию выключен."""
import array
import atexit
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from editor.theme_preferences import load_music, save_music
from support.i18n import _

EXTENSIONS = ('.wav', '.mp3', '.ogg', '.flac')
RATE = 44100
FADE = 0.6
MAX_GAIN = 0.8


def find_tracks(root):
    folder = Path(root) / 'assets' / 'ambient'
    items = []
    if folder.is_dir():
        for file in sorted(folder.iterdir()):
            if file.is_file() and file.suffix.lower() in EXTENSIONS:
                items.append((file.stem.replace('_', ' '), file))
    return items


def gain_for(volume):
    share = max(0, min(100, int(volume))) / 100
    return MAX_GAIN * share * share


def decode(path):
    import miniaudio
    import numpy as np
    raw = Path(path).read_bytes()
    decoded = miniaudio.decode(raw, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=2, sample_rate=RATE)
    return np.frombuffer(decoded.samples, dtype=np.int16).copy()


class Engine:
    """Считает звук без устройства: удобно проверять и не зависит от окна."""

    def __init__(self):
        self.lock = threading.Lock()
        self.data = None
        self.pos = 0
        self.index = -1
        self.swap = None
        self.next = None
        self.finished = False
        self.gain = 0.0
        self.target = 0.0
        self.paused = False
        self.repeat = False

    def chunk(self, frames, np):
        need = frames * 2
        with self.lock:
            if self.swap is not None:
                self.index, self.data = self.swap
                self.swap = None
                self.pos = 0
            step = frames / (RATE * FADE)
            goal = 0.0 if self.paused else self.target
            start = self.gain
            end = min(goal, start + step) if goal > start else max(goal, start - step)
            self.gain = end
            data = self.data
            if data is None or len(data) < 2 or (start <= 0.0 and end <= 0.0):
                return np.zeros(need, dtype=np.int16)
            parts = []
            got = 0
            while got < need:
                take = min(need - got, len(data) - self.pos)
                parts.append(data[self.pos:self.pos + take])
                self.pos += take
                got += take
                if self.pos >= len(data):
                    self.pos = 0
                    self.finished = True
                    if self.next is not None and not self.repeat:
                        self.index, data = self.next
                        self.data = data
                        self.next = None
        ramp = np.repeat(np.linspace(start, end, frames, dtype=np.float32), 2)
        return (np.concatenate(parts).astype(np.float32) * ramp).astype(np.int16)


class Ambient:

    def __init__(self, a, bar):
        self.a = a
        self.path = Path(a.root) / 'editor_settings.json'
        self.tracks = find_tracks(a.root)
        self.prefs = load_music(self.path)
        self.engine = Engine()
        self.device = None
        self.backend = ''
        self.popup = None
        self.on = False
        self.index = 0
        names = [name for name, _ignored in self.tracks]
        if self.prefs['track'] in names:
            self.index = names.index(self.prefs['track'])
        self.engine.target = 0.0
        self.engine.repeat = self.prefs['repeat']
        self.toggle = ttk.Button(bar, text=_('♪ выкл'), width=7, command=self.switch)
        self.toggle.pack(side='right', padx=(0, 3))
        self.more = ttk.Button(bar, text='▾', width=2, command=self.open_popup)
        self.more.pack(side='right', padx=(3, 0))
        atexit.register(self.shutdown)
        a.window.after(400, self.tick)
        if self.prefs['on'] and self.tracks:
            a.window.after(1200, self.switch)

    def log(self, text, *args):
        try:
            self.a.log.info('Фоновая музыка: ' + text, *args)
        except Exception:
            pass

    def save(self):
        name = self.tracks[self.index][0] if self.tracks else ''
        try:
            save_music(self.path, on=self.on, volume=self.prefs['volume'], track=name, repeat=self.prefs['repeat'])
        except OSError:
            self.log(_('не удалось сохранить настройки'))

    def open_device(self):
        if self.device is not None:
            return True
        try:
            import miniaudio
            import numpy as np

            def stream():
                frames = yield b''
                while True:
                    out = array.array('h')
                    out.frombytes(self.engine.chunk(frames, np).tobytes())
                    frames = yield out
            gen = stream()
            next(gen)
            device = miniaudio.PlaybackDevice(output_format=miniaudio.SampleFormat.SIGNED16, nchannels=2, sample_rate=RATE, buffersize_msec=150)
            device.start(gen)
            self.device = device
            self.backend = 'miniaudio'
            return True
        except Exception as exc:
            self.log(_('miniaudio недоступен (%s)'), exc)
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.backend = 'pygame'
            self.device = 'pygame'
            return True
        except Exception as exc:
            self.log(_('звук недоступен (%s)'), exc)
            return False

    def close_device(self):
        device, self.device = self.device, None
        try:
            if device == 'pygame':
                import pygame
                pygame.mixer.music.stop()
            elif device is not None:
                device.stop()
                device.close()
        except Exception:
            pass

    def load(self, index):
        if not self.tracks:
            return
        file = self.tracks[index][1]
        if self.backend == 'pygame':
            try:
                import pygame
                pygame.mixer.music.load(str(file))
                pygame.mixer.music.play(-1)
                pygame.mixer.music.set_volume(gain_for(self.prefs['volume']))
            except Exception as exc:
                self.log(_('pygame не открыл %s (%s)'), file.name, exc)
            return

        def work():
            try:
                data = decode(file)
            except Exception as exc:
                self.log(_('не удалось открыть %s (%s)'), file.name, exc)
                return
            with self.engine.lock:
                self.engine.swap = (index, data)
                self.engine.next = None
            self.engine.finished = True
        threading.Thread(target=work, daemon=True).start()

    def preload_next(self):
        if len(self.tracks) < 2 or self.backend != 'miniaudio' or self.prefs['repeat']:
            return
        current = self.engine.index if self.engine.index >= 0 else self.index
        following = (current + 1) % len(self.tracks)
        file = self.tracks[following][1]

        def work():
            try:
                data = decode(file)
            except Exception as exc:
                self.log(_('не удалось подготовить %s (%s)'), file.name, exc)
                return
            with self.engine.lock:
                self.engine.next = (following, data)
        threading.Thread(target=work, daemon=True).start()

    def switch(self):
        if not self.tracks:
            self.open_popup()
            return
        self.on = not self.on
        if self.on:
            if not self.open_device():
                self.on = False
                return
            self.engine.target = gain_for(self.prefs['volume'])
            if self.engine.data is None:
                self.load(self.index)
            elif self.backend == 'pygame':
                self.load(self.index)
        else:
            self.engine.target = 0.0
            if self.backend == 'pygame':
                self.close_device()
            else:
                self.a.window.after(int(FADE * 1000) + 300, self.maybe_close)
        self.refresh()
        self.save()

    def maybe_close(self):
        if not self.on:
            self.close_device()

    def select(self, index):
        if not self.tracks:
            return
        self.index = index % len(self.tracks)
        if self.on:
            self.load(self.index)
        self.save()
        self.refresh()

    def set_volume(self, value):
        self.prefs['volume'] = max(0, min(100, int(float(value))))
        if self.on:
            self.engine.target = gain_for(self.prefs['volume'])
            if self.backend == 'pygame':
                try:
                    import pygame
                    pygame.mixer.music.set_volume(gain_for(self.prefs['volume']))
                except Exception:
                    pass

    def toggle_repeat(self):
        self.prefs['repeat'] = not self.prefs['repeat']
        self.engine.repeat = self.prefs['repeat']
        if not self.prefs['repeat'] and self.on:
            self.preload_next()
        self.refresh()
        self.save()

    def refresh(self):
        try:
            if self.popup is not None and self.popup.winfo_exists():
                self.again.configure(text=_('↻ повтор трека: вкл') if self.prefs['repeat'] else _('↻ повтор трека: выкл'))
            self.toggle.configure(text=_('♪ вкл') if self.on else _('♪ выкл'))
            if self.tracks and self.popup is not None and self.popup.winfo_exists():
                self.box.current(self.index)
        except tk.TclError:
            pass

    def tick(self):
        try:
            window = self.a.window
            try:
                self.engine.paused = bool(int(window.attributes('-disabled')))
            except Exception:
                self.engine.paused = False
            if self.on and self.backend == 'miniaudio':
                if self.engine.index >= 0 and self.engine.index != self.index:
                    self.index = self.engine.index
                    self.refresh()
                if self.engine.finished:
                    self.engine.finished = False
                    self.preload_next()
            window.after(400, self.tick)
        except tk.TclError:
            pass

    def open_popup(self):
        if self.popup is not None and self.popup.winfo_exists():
            self.popup.destroy()
            return
        top = tk.Toplevel(self.a.window)
        self.popup = top
        top.title(_('Музыка'))
        top.resizable(False, False)
        top.transient(self.a.window)
        body = ttk.Frame(top, padding=10)
        body.pack(fill='both', expand=True)
        if not self.tracks:
            ttk.Label(body, text=_('Треков нет. Положи файлы wav, mp3, ogg или flac\nв папку assets/ambient.'), justify='left').pack(anchor='w')
        else:
            ttk.Label(body, text=_('Трек')).pack(anchor='w')
            self.box = ttk.Combobox(body, values=[n for n, _ignored in self.tracks], state='readonly', width=30)
            self.box.current(self.index)
            self.box.pack(fill='x', pady=(2, 8))
            self.box.bind('<<ComboboxSelected>>', lambda e: self.select(self.box.current()))
            ttk.Label(body, text=_('Громкость')).pack(anchor='w')
            scale = ttk.Scale(body, from_=0, to=100, orient='horizontal', length=220, command=self.set_volume)
            scale.set(self.prefs['volume'])
            scale.pack(fill='x', pady=(2, 8))
            scale.bind('<ButtonRelease-1>', lambda e: self.save())
            row = ttk.Frame(body)
            row.pack(fill='x')
            ttk.Button(row, text='◀', width=3, command=lambda: self.select(self.index - 1)).pack(side='left')
            ttk.Button(row, text='▶', width=3, command=lambda: self.select(self.index + 1)).pack(side='left', padx=4)
            self.again = ttk.Button(body, text='', command=self.toggle_repeat)
            self.again.pack(fill='x', pady=(8, 0))
            self.refresh()
        top.bind('<Escape>', lambda e: top.destroy())
        top.update_idletasks()
        x = self.more.winfo_rootx() + self.more.winfo_width() - top.winfo_reqwidth()
        y = self.more.winfo_rooty() + self.more.winfo_height() + 4
        top.geometry('+%d+%d' % (max(0, x), y))

    def shutdown(self):
        try:
            self.engine.target = 0.0
            self.close_device()
        except Exception:
            pass


def install(a, bar):
    try:
        a.ambient = Ambient(a, bar)
    except Exception:
        a.log.exception('Фоновая музыка не запущена')
