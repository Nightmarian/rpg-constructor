import copy
import json
import subprocess
import sys
import time
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageTk
from support.keys import normalize
from support.i18n import _

BASE = Path(__file__).resolve().parent.parent
DEBUG = BASE / 'icon_debug.txt'

def debug_write(text):
    try:
        with DEBUG.open('a', encoding='utf-8') as file:
            file.write(datetime.now().strftime('%Y-%m-%d %H:%M:%S') + ' | ' + text + '\n')
    except Exception:
        pass

def prepare_icon():
    debug_write('BASE=' + str(BASE))
    for name in (_('Иконка'), _('иконка')):
        folder = BASE / name
        debug_write('CHECK=' + str(folder) + ' exists=' + str(folder.is_dir()))
        if not folder.is_dir():
            continue
        source = None
        for pattern in ('*.png', '*.gif', '*.jpg', '*.jpeg'):
            for path in sorted(folder.glob(pattern)):
                source = path
                break
            if source:
                break
        debug_write('SOURCE=' + str(source))
        if not source:
            continue
        ico = folder / 'icon.ico'
        try:
            if not ico.exists():
                image = Image.open(source)
                image.save(ico, format='ICO', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
                debug_write('ICO_CREATED=' + str(ico))
            else:
                debug_write('ICO_EXISTS=' + str(ico))
            return ico
        except Exception as exc:
            debug_write('ICO_ERROR=' + repr(exc))
    return None

def apply_icon(window):
    try:
        ico = prepare_icon()
        debug_write('APPLY=' + str(ico))
        if ico:
            window.iconbitmap(str(ico))
            debug_write('APPLIED')
    except Exception as exc:
        debug_write('APPLY_ERROR=' + repr(exc))

class GameWindow:
    def __init__(self, a, display_mode='fit', fps=30, fullscreen=False):
        self.a = a
        self.display_mode = display_mode
        self.fps = fps
        self.base_fps = fps
        self.keys = set()
        self.raw_down = set()
        self.running = True
        self.recording = False
        self.samples = []
        self.record_start = 0.0
        self.last = time.perf_counter()
        self.video = None
        self.video_active = False
        self.fullscreen = False
        self.zoom = 1.0
        self.photo = None
        self.photo_size = None
        width, height = a.project['output_size']
        width = min(width, a.window.winfo_screenwidth() - 40)
        height = min(height, a.window.winfo_screenheight() - 140)
        self.base_size = (width, height)
        self.window = tk.Toplevel(a.window)
        self.window.title(_('Игра'))
        self.window.geometry(f'{width}x{height}')
        self.window.resizable(False, False)
        apply_icon(self.window)
        apply_icon(self.a.window)
        self.window.configure(bg='black')
        self.canvas = tk.Canvas(self.window, bg='black', highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.back = self.canvas.create_rectangle(0, 0, 1, 1, fill='black', outline='')
        self.item = self.canvas.create_image(0, 0, anchor='nw')
        self.bar = ttk.Frame(self.window, padding=4)
        self.bar.pack(side='bottom', fill='x')
        self.status = tk.StringVar(value=_('WASD/стрелки — движение, Пробел/Enter — действие, F11 — полный экран, Escape — выход'))
        ttk.Label(self.bar, textvariable=self.status, anchor='w').pack(side='left', fill='x', expand=True)
        self.record_button = ttk.Button(self.bar, text=_('Запись'), command=self.start_record)
        self.record_button.pack(side='right', padx=3)
        self.stop_button = ttk.Button(self.bar, text=_('Стоп'), command=self.stop_record, state='disabled')
        self.stop_button.pack(side='right', padx=3)
        self.mp4_button = ttk.Button(self.bar, text='MP4', command=self.export_mp4, state='disabled')
        self.mp4_button.pack(side='right', padx=3)
        self.screen_record_button = ttk.Button(self.bar, text=_('Запись экрана'), command=self.open_screen_recorder)
        self.screen_record_button.pack(side='right', padx=3)
        self.canvas.focus_set()
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.window.bind('<KeyPress>', self.key_down)
        self.window.bind('<MouseWheel>', lambda e: self.zoom_by(1.1 if e.delta > 0 else 1 / 1.1))
        self.window.bind('<KeyRelease>', self.key_up)
        self.window.bind('<FocusOut>', lambda e: (self.keys.clear(), self.raw_down.clear(), self.confine(False)))
        self.window.bind('<FocusIn>', lambda e: self.confine(self.fullscreen))
        self.a.world.video_callback = self.play_video
        self.pointer = (0, 0)
        self.draw_size = (1, 1)
        self.menu_shown = False
        self.menu = self.make_menu()
        self.canvas.bind('<Motion>', self.mouse_move)
        self.canvas.bind('<Button-1>', self.mouse_click)
        self.canvas.bind('<ButtonRelease-1>', self.mouse_release)
        self.window.after(30, self.tick)
        if fullscreen:
            self.window.after(150, self.toggle_fullscreen)

    def make_menu(self):
        try:
            from project.menu_config import ensure
            if not ensure(self.a.project).get('enabled'):
                return None
            from engine.menu import Menu
            from engine.saves import Saves
            menu = Menu(self.a.root, self.a.project, self.a.world, Saves(self.a.root, getattr(self.a, 'path', None)), self.close)
            menu.host = self
            menu.start()
            menu.open('title')
            return menu
        except Exception:
            self.a.log.exception('Game menu')
            return None

    def key_up(self, e):
        raw = normalize(e.keysym, e.keycode)
        self.raw_down.discard(raw)
        self.keys.discard(self.menu.translate(raw) if self.menu is not None else raw)

    def resolution_options(self):
        out_w, out_h = self.a.project['output_size']
        screen_w = self.a.window.winfo_screenwidth()
        screen_h = self.a.window.winfo_screenheight()
        sizes = []
        for height in (540, 720, 900, 1080, 1200, 1440, 1800, 2160):
            width = round(height * out_w / out_h / 2) * 2
            if width <= 3840:
                sizes.append((width, height))
        return sizes

    def default_resolution(self):
        return self.base_size

    def set_resolution(self, width, height):
        if self.fullscreen:
            return
        self.window.update_idletasks()
        ratio = min(1.0, (self.a.window.winfo_screenwidth() - 40) / width, (self.a.window.winfo_screenheight() - 140) / height)
        self.window.geometry('%dx%d' % (int(width * ratio), int(height * ratio) + self.bar.winfo_height()))

    def mouse_release(self, e):
        if self.menu is not None:
            self.menu.release()

    def local(self, e):
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        w, h = self.draw_size
        return (e.x - (width - w) // 2, e.y - (height - h) // 2)

    def mouse_move(self, e):
        self.pointer = (e.x, e.y)
        if self.menu is not None and self.menu.active and not self.video_active:
            if self.menu.dragging is not None:
                self.menu.drag(self.local(e), self.draw_size)
            else:
                self.menu.hover(self.local(e), self.draw_size)

    def mouse_click(self, e):
        self.canvas.focus_set()
        if self.menu is not None and self.menu.active and not self.video_active:
            self.menu.click(self.local(e), self.draw_size)

    def menu_frame(self, frame, width, height):
        overlay = self.menu.render(frame.size)
        frame = Image.alpha_composite(frame.convert('RGBA'), overlay).convert('RGB')
        sprite = self.menu.cursor_sprite(frame.size)
        if sprite is not None:
            image, hot = sprite
            x = self.pointer[0] - (width - frame.width) // 2 - hot[0]
            y = self.pointer[1] - (height - frame.height) // 2 - hot[1]
            frame.paste(image, (x, y), image)
        return frame

    def view(self):
        base = self.a.project['camera_zoom']
        width, height = self.a.project['output_size']
        return (960 / base / self.zoom, 960 * height / width / base / self.zoom)

    def zoom_by(self, factor):
        self.zoom = max(0.5, min(3.0, self.zoom * factor))

    def open_screen_recorder(self):
        try:
            if getattr(sys, 'frozen', False):
                command = [sys.executable, '--recorder']
            else:
                command = [sys.executable, str(BASE / 'main.py'), '--recorder']
            process = subprocess.Popen(
                command,
                cwd=str(Path(self.a.root)),
                creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
            )
            self.a.log.info('Screen recorder started pid=%s command=%s', process.pid, command)
            self.window.after(1500, lambda: self.check_recorder(process))
        except Exception:
            self.a.log.exception('Screen recorder')
            messagebox.showerror(_('Запись экрана'), _('Не удалось открыть запись экрана. Смотри журнал.'), parent=self.window)

    def check_recorder(self, process):
        code = process.poll()
        if code is not None and code != 0:
            self.a.log.error('Screen recorder exited with code %s', code)
            messagebox.showerror(_('Запись экрана'), _('Запись экрана закрылась с ошибкой (код {0}). Запусти run_debug.bat и посмотри текст ошибки.').format(str(code)), parent=self.window)

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.window.attributes('-fullscreen', self.fullscreen)
        self.window.after(250, lambda: self.confine(self.fullscreen))
        if self.fullscreen:
            self.bar.pack_forget()
        else:
            width, height = self.a.project['output_size']
            width = min(width, self.window.winfo_screenwidth() - 40)
            height = min(height, self.window.winfo_screenheight() - 140)
            self.window.geometry(f'{width}x{height}')
            self.bar.pack(side='bottom', fill='x')
        self.photo = None
        self.photo_size = None
        self.canvas.focus_set()

    def confine(self, on):
        try:
            import ctypes
            from ctypes import wintypes
            if on and self.running:
                self.window.update_idletasks()
                x = self.window.winfo_rootx()
                y = self.window.winfo_rooty()
                rect = wintypes.RECT(x, y, x + self.window.winfo_width(), y + self.window.winfo_height())
                ctypes.windll.user32.ClipCursor(ctypes.byref(rect))
            else:
                ctypes.windll.user32.ClipCursor(None)
        except Exception:
            pass

    def set_fps_limit(self, value):
        self.fps = self.base_fps if value == 0 else (0 if value == -1 else value)

    def play_video(self, file, fit='auto'):
        try:
            from engine.video_player import VideoWindow
            self.video = VideoWindow(self.a, file, self.a.world.video_finished, parent=self.window, canvas=self.canvas, controller=self, fit=fit)
        except Exception:
            self.a.log.exception('Game video')
            messagebox.showerror(_('Видео'), _('Не удалось открыть видео. Смотри журнал.'), parent=self.window)
            self.video_active = False
            self.a.world.video_finished()

    def close_video(self):
        if self.video:
            self.video.close()
            self.video = None

    def sample_now(self):
        if self.recording:
            self.samples.append(self.a.world.snapshot(time.perf_counter() - self.record_start))

    def key_down(self, e):
        raw = normalize(e.keysym, e.keycode)
        menu = self.menu
        if menu is not None and menu.capturing is not None:
            if raw not in self.raw_down:
                self.raw_down.add(raw)
                menu.capture(raw)
            return
        self.raw_down.add(raw)
        key = menu.translate(raw) if menu is not None else raw
        if key is None:
            return
        first = key not in self.keys
        self.keys.add(key)
        world = self.a.world
        menu = self.menu
        if menu is not None and menu.active:
            if key == 'f11':
                if first:
                    self.toggle_fullscreen()
            elif first or (menu.capturing is None and key in ('Left', 'Right', 'a', 'd')):
                menu.key(key)
            return
        if key in ('plus', 'equal', 'kp_add'):
            self.zoom_by(1.1)
            return
        if key in ('minus', 'kp_subtract'):
            self.zoom_by(1 / 1.1)
            return
        if key in ('0', 'kp_0'):
            self.zoom = 1.0
            return
        if key == 'f11':
            if first:
                self.toggle_fullscreen()
            return
        if key == 'Escape' and world.choice_cancelable():
            if first:
                world.cancel_choice()
                self.sample_now()
            return
        if key == 'Escape' and menu is not None:
            if first:
                self.keys.clear()
                menu.open('pause')
            return
        if key == 'Escape':
            if self.fullscreen:
                self.toggle_fullscreen()
                return
            self.close()
            return
        if world.choice is not None and key in ('Up', 'Down', 'w', 's'):
            if first:
                world.choice_step(-1 if key in ('Up', 'w') else 1)
                self.sample_now()
            return
        if self.video_active and key in ('space', 'Return'):
            if first:
                self.close_video()
            return
        if first and key in ('space', 'Return'):
            try:
                world.interact()
                self.sample_now()
            except Exception:
                self.a.log.exception('Game interact')

    def start_record(self):
        if self.recording:
            return
        self.samples = [self.a.world.snapshot(0.0)]
        self.record_start = time.perf_counter()
        self.recording = True
        self.record_button.config(state='disabled')
        self.stop_button.config(state='normal')
        self.mp4_button.config(state='disabled')
        self.a.log.info('Game capture started')

    def stop_record(self):
        if not self.recording:
            return
        self.samples.append(self.a.world.snapshot(time.perf_counter() - self.record_start))
        self.recording = False
        self.record_button.config(state='normal')
        self.stop_button.config(state='disabled')
        folder = self.a.root / 'recordings'
        folder.mkdir(exist_ok=True)
        path = folder / datetime.now().strftime('take_%Y%m%d_%H%M%S_%f.json')
        path.write_text(json.dumps(dict(take_version=4, project=self.a.project, samples=self.samples), ensure_ascii=False), encoding='utf-8')
        self.a.take = (copy.deepcopy(self.samples), copy.deepcopy(self.a.project), copy.copy(self.a.scene))
        self.mp4_button.config(state='normal')
        self.status.set(_('Дубль готов: {0} | Нажми MP4').format(path.name))
        self.a.log.info('Game capture saved %s', path)

    def export_mp4(self):
        if not self.a.take:
            messagebox.showinfo('MP4', _('Сначала сделай запись и нажми «Стоп».'), parent=self.window)
            return
        try:
            from editor.export_ui import start
            start(self.a)
        except Exception:
            self.a.log.exception('MP4 export')
            messagebox.showerror('MP4', _('Ошибка экспорта. Смотри журнал.'), parent=self.window)

    def close(self):
        if self.recording:
            self.stop_record()
        self.running = False
        self.confine(False)
        if self.menu is not None:
            self.menu.shutdown()
        self.a.keys.clear()
        try:
            self.window.destroy()
        except Exception:
            pass

    def show_frame(self, frame, width, height):
        self.canvas.coords(self.back, 0, 0, width, height)
        self.canvas.tag_lower(self.back)
        if self.photo is not None and self.photo_size == frame.size:
            self.photo.paste(frame)
        else:
            self.photo = ImageTk.PhotoImage(frame)
            self.photo_size = frame.size
            self.canvas.itemconfig(self.item, image=self.photo)
        self.canvas.coords(self.item, (width - frame.width) // 2, (height - frame.height) // 2)

    def tick(self):
        if not self.running or not self.window.winfo_exists():
            return
        started = time.perf_counter()
        dt = min(0.25, max(0, started - self.last))
        self.last = started
        try:
            width = max(1, self.canvas.winfo_width())
            height = max(1, self.canvas.winfo_height())
            menu = self.menu
            fx = menu.advance() if menu is not None else None
            if self.a.world.save_request is not None:
                request = self.a.world.save_request
                if menu is None:
                    self.a.world.save_request = None
                elif not menu.active and menu.trans is None:
                    self.a.world.save_request = None
                    menu.save_point(request)
            showing = menu is not None and menu.active
            if showing != self.menu_shown:
                self.menu_shown = showing
                self.keys.clear()
                hidden = menu is not None and (not showing or menu.has_cursor())
                self.canvas.config(cursor='none' if hidden else '')
            if not showing:
                self.a.world.update(self.keys, dt, self.a.scene.size(self.a.project, self.a.world.map_id), self.a.collisions.get())
                if self.recording:
                    self.samples.append(self.a.world.snapshot(started - self.record_start))
            target_w, target_h = self.a.project['output_size']
            scale = min(width / target_w, height / target_h)
            draw_w = max(2, round(target_w * scale))
            draw_h = max(2, round(target_h * scale))
            self.draw_size = (draw_w, draw_h)
            if showing and menu.opaque():
                frame = menu.background_image((draw_w, draw_h)) if menu.animated() else Image.new('RGB', (draw_w, draw_h))
            else:
                render = (draw_w, draw_h) if draw_w <= target_w else (target_w, target_h)
                frame = self.a.scene.draw(self.a.project, self.a.world.view_state(), render, view=self.view())
                if frame.size != (draw_w, draw_h):
                    method = Image.Resampling.NEAREST if self.fullscreen else Image.Resampling.BILINEAR
                    frame = frame.resize((draw_w, draw_h), method)
            if showing and menu.want_shot and not menu.opaque():
                menu.set_shot(frame)
            elif menu is not None and menu.auto_pending is not None and not showing:
                menu.set_shot(frame)
                menu.auto_save()
            if showing:
                frame = self.menu_frame(frame, width, height)
            if fx is not None:
                frame = menu.apply_fx(frame, fx)
            self.show_frame(frame, width, height)
            if self.recording:
                self.status.set(_('ЗАПИСЬ {0:.1f} с | Стоп → MP4').format(started - self.record_start))
        except Exception:
            self.a.log.exception('Game window')
            self.close()
            return
        budget = 1000 / self.fps if self.fps else 0
        delay = max(1, round(budget - (time.perf_counter() - started) * 1000))
        self.window.after(delay, self.tick)
