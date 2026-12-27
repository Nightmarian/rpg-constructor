import ctypes
import math
import os
import subprocess
import sys
from pathlib import Path
import threading
import time
from ctypes import wintypes
import pygame
from pygame._sdl2.video import Window, Renderer, Texture
from tkinter import messagebox
from PIL import Image

KEYS = {
    pygame.K_UP: 'Up', pygame.K_DOWN: 'Down', pygame.K_LEFT: 'Left', pygame.K_RIGHT: 'Right',
    pygame.K_SPACE: 'space', pygame.K_RETURN: 'Return', pygame.K_KP_ENTER: 'Return',
    pygame.K_ESCAPE: 'Escape', pygame.K_F11: 'f11', pygame.K_DELETE: 'Delete',
}
SCANCODES = {pygame.KSCAN_W: 'w', pygame.KSCAN_A: 'a', pygame.KSCAN_S: 's', pygame.KSCAN_D: 'd'}


BASE = Path(__file__).resolve().parent.parent


class DEVMODEW(ctypes.Structure):
    _fields_ = [('dmDeviceName', ctypes.c_wchar * 32), ('dmSpecVersion', wintypes.WORD), ('dmDriverVersion', wintypes.WORD), ('dmSize', wintypes.WORD), ('dmDriverExtra', wintypes.WORD), ('dmFields', wintypes.DWORD), ('dmPositionX', ctypes.c_long), ('dmPositionY', ctypes.c_long), ('dmDisplayOrientation', wintypes.DWORD), ('dmDisplayFixedOutput', wintypes.DWORD), ('dmColor', ctypes.c_short), ('dmDuplex', ctypes.c_short), ('dmYResolution', ctypes.c_short), ('dmTTOption', ctypes.c_short), ('dmCollate', ctypes.c_short), ('dmFormName', ctypes.c_wchar * 32), ('dmLogPixels', wintypes.WORD), ('dmBitsPerPel', wintypes.DWORD), ('dmPelsWidth', wintypes.DWORD), ('dmPelsHeight', wintypes.DWORD), ('dmDisplayFlags', wintypes.DWORD), ('dmDisplayFrequency', wintypes.DWORD), ('dmICMMethod', wintypes.DWORD), ('dmICMIntent', wintypes.DWORD), ('dmMediaType', wintypes.DWORD), ('dmDitherType', wintypes.DWORD), ('dmReserved1', wintypes.DWORD), ('dmReserved2', wintypes.DWORD), ('dmPanningWidth', wintypes.DWORD), ('dmPanningHeight', wintypes.DWORD)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT), ('rcWork', wintypes.RECT), ('dwFlags', wintypes.DWORD), ('szDevice', ctypes.c_wchar * 32)]


def monitor_rate(hwnd):
    try:
        user32 = ctypes.windll.user32
        user32.MonitorFromWindow.restype = wintypes.HANDLE
        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        monitor = user32.MonitorFromWindow(hwnd, 2)
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFOEXW)]
        if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return 0
        mode = DEVMODEW()
        mode.dmSize = ctypes.sizeof(DEVMODEW)
        if not user32.EnumDisplaySettingsW(info.szDevice, -1, ctypes.byref(mode)):
            return 0
        return int(mode.dmDisplayFrequency)
    except Exception:
        return 0


def key_name(event):
    name = SCANCODES.get(getattr(event, 'scancode', None))
    if name:
        return name
    name = KEYS.get(event.key)
    if name:
        return name
    return pygame.key.name(event.key).lower()


def clip_cursor(hwnd):
    try:
        user32 = ctypes.windll.user32
        if hwnd:
            rect = wintypes.RECT()
            user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            user32.ClipCursor.argtypes = [ctypes.POINTER(wintypes.RECT)]
            user32.ClipCursor(ctypes.byref(rect))
        else:
            user32.ClipCursor.argtypes = [ctypes.c_void_p]
            user32.ClipCursor(None)
    except Exception:
        pass


class GpuGame:

    def __init__(self, a, settings=None):
        self.started_at = time.perf_counter()
        self.a = a
        self.settings = settings or {}
        self.keys = set()
        self.running = True
        self.video = None
        self.fullscreen = False
        self.textures = {}
        self.tile_cache = {}
        self.old_video_callback = a.world.video_callback
        a.world.video_callback = self.play_video
        width, height = a.project['output_size']
        pygame.display.init()
        try:
            screen_w, screen_h = pygame.display.get_desktop_sizes()[0]
            ratio = min(1.0, (screen_w - 40) / width, (screen_h - 120) / height)
            width = max(320, int(width * ratio))
            height = max(180, int(height * ratio))
        except Exception:
            pass
        self.size = (width, height)
        self.base_size = (width, height)
        try:
            self.window = Window('Игра', size=(width, height), resizable=True, hidden=True)
            self.hidden = True
        except TypeError:
            self.window = Window('Игра', size=(width, height), resizable=True)
            self.hidden = False
        try:
            self.renderer = Renderer(self.window, vsync=bool(self.settings.get('vsync', True)))
        except Exception:
            a.log.exception('GPU renderer vsync')
            self.renderer = Renderer(self.window, vsync=False)
        self.renderer.logical_size = (width, height)
        try:
            self.hwnd = ctypes.windll.user32.FindWindowW(None, 'Игра')
        except Exception:
            self.hwnd = 0
        self.rate = 60
        self.rate_check = 0.0
        self.update_rate()
        self.due = 0.0
        self.timer = False
        try:
            ctypes.windll.winmm.timeBeginPeriod(1)
            self.timer = True
        except Exception:
            pass
        self.modes = self.make_modes()
        self.last = time.perf_counter()
        self.stat_time = self.last
        self.stat_frames = 0
        self.stat_plan = 0.0
        self.stat_draw = 0.0
        self.stat_world = 0.0
        self.stat_present = 0.0
        self.overlay_key = None
        self.overlay_texture = None
        self.overlay_box = (0, 0, 1, 1)
        self.zoom = 1.0
        self.hud_on = bool(self.settings.get('stats', False))
        self.hud_stats = ''
        self.hud_key = None
        self.hud_texture = None
        self.hud_font = None
        self.hint_until = time.perf_counter() + 6.0
        try:
            font_started = time.perf_counter()
            pygame.font.init()
            self.hud_font = pygame.font.SysFont('segoeui,arial,tahoma', 16)
            a.log.info('Старт: шрифты за %.2f с', time.perf_counter() - font_started)
        except Exception:
            self.a.log.exception('GPU font')
        try:
            import faulthandler
            folder = Path(os.environ.get('RPGC_LOG_DIR') or Path(a.log_path).parent)
            folder.mkdir(parents=True, exist_ok=True)
            if not faulthandler.is_enabled():
                self.crash_log = open(folder / 'native_crash.log', 'a', encoding='utf-8')
                faulthandler.enable(self.crash_log, all_threads=True)
        except Exception:
            pass
        self.mouse_pos = (0, 0)
        self.focused = True
        self.clip_at = 0.0
        self.bg_textures = {}
        self.noise_textures = []
        self.menu_shown = False
        self.menu_key = None
        self.menu_texture = None
        self.cursor_image = None
        self.cursor_texture = None
        self.menu = None
        try:
            from project.menu_config import ensure
            if ensure(a.project).get('enabled'):
                from engine.menu import Menu
                from engine.saves import Saves
                self.menu = Menu(a.root, a.project, a.world, Saves(a.root, getattr(a, 'path', None)), self.close)
                self.menu.host = self
                menu_started = time.perf_counter()
                self.menu.start()
                self.menu.open('title')
                a.log.info('Старт: меню в окне за %.2f с', time.perf_counter() - menu_started)
        except Exception:
            a.log.exception('GPU menu')
            self.menu = None
        try:
            from engine.music import jukebox, place_music
            jukebox.enable()
            jukebox.set_place(place_music(a.world), reset=True)
        except Exception:
            a.log.exception('Map music')
        a.log.info('GPU window started size=%s refresh=%s in %.2f s', self.size, self.rate, time.perf_counter() - self.started_at)
        self.lock_editor(True)
        a.window.after(1, self.tick)

    @property
    def scene(self):
        return self.a.scene

    def update_rate(self):
        rate = monitor_rate(self.hwnd) if self.hwnd else 0
        if rate < 30:
            try:
                rate = pygame.display.get_current_refresh_rate()
            except Exception:
                rate = 0
        self.rate = rate if rate and rate >= 30 else 60
        mode = self.settings.get('fps_mode', 'auto')
        if mode == 'fixed':
            self.frame_time = 1.0 / max(10, int(self.settings.get('fps_value', 60)))
        elif mode == 'unlimited':
            self.frame_time = 0.0
        else:
            self.frame_time = 1.0 / self.rate
        limit = getattr(self, 'fps_limit', 0)
        if limit == -1:
            self.frame_time = 0.0
        elif limit > 0:
            self.frame_time = 1.0 / limit
        self.rate_check = time.perf_counter() + 2.0

    def make_modes(self):
        modes = {'normal': pygame.BLENDMODE_BLEND, 'add': pygame.BLENDMODE_ADD}
        modes['multiply'] = pygame.BLENDMODE_MOD
        modes['screen'] = pygame.BLENDMODE_ADD
        try:
            alpha = (pygame.BLENDFACTOR_ONE, pygame.BLENDFACTOR_ONE_MINUS_SRC_ALPHA, pygame.BLENDOPERATION_ADD)
            modes['multiply'] = self.renderer.compose_custom_blend_mode(
                (pygame.BLENDFACTOR_DST_COLOR, pygame.BLENDFACTOR_ONE_MINUS_SRC_ALPHA, pygame.BLENDOPERATION_ADD), alpha)
            modes['screen'] = self.renderer.compose_custom_blend_mode(
                (pygame.BLENDFACTOR_ONE_MINUS_DST_COLOR, pygame.BLENDFACTOR_ONE, pygame.BLENDOPERATION_ADD), alpha)
        except Exception:
            self.a.log.exception('Custom blend modes unavailable')
        return modes

    def play_video(self, file, fit='auto'):
        try:
            from engine.video_player import prepare_vlc, apply_fit, apply_volume
            vlc = prepare_vlc()
            hwnd = self.hwnd or ctypes.windll.user32.FindWindowW(None, 'Игра')
            if not hwnd:
                raise RuntimeError('Не найдено окно игры для видео')
            ended = threading.Event()
            instance = vlc.Instance('--no-video-title-show')
            player = instance.media_player_new()
            try:
                player.video_set_key_input(False)
                player.video_set_mouse_input(False)
            except Exception:
                pass
            player.set_hwnd(hwnd)
            media = instance.media_new(str(file))
            player.set_media(media)
            apply_fit(vlc, player, media, fit, self.size, file)
            manager = player.event_manager()
            manager.event_attach(vlc.EventType.MediaPlayerEndReached, lambda event: ended.set())
            manager.event_attach(vlc.EventType.MediaPlayerEncounteredError, lambda event: ended.set())
            self.keys.clear()
            self.video = dict(player=player, instance=instance, ended=ended, started=time.perf_counter())
            try:
                from engine.music import jukebox
                jukebox.set_hold(True)
            except Exception:
                pass
            player.play()
            apply_volume(player, self.a.window)
        except Exception:
            self.a.log.exception('GPU video')
            self.video = None
            try:
                from engine.music import jukebox
                jukebox.set_hold(False)
            except Exception:
                pass
            messagebox.showerror('Видео', 'Не удалось открыть видео. Смотри журнал.', parent=self.a.window)
            self.a.world.video_finished()

    def stop_video(self, finish=True):
        video = self.video
        if video is None:
            return
        self.video = None
        try:
            from engine.music import jukebox
            jukebox.set_hold(False)
        except Exception:
            pass
        try:
            video['player'].stop()
            video['player'].set_hwnd(0)
            video['player'].release()
            video['instance'].release()
        except Exception:
            self.a.log.exception('GPU video stop')
        self.keys.clear()
        self.last = time.perf_counter()
        self.overlay_key = None
        if finish:
            self.a.world.video_finished()

    def texture(self, image):
        hit = self.textures.get(id(image))
        if hit is not None and hit[0] is image:
            return hit[1]
        if len(self.textures) > 400:
            self.textures.clear()
        original = image
        try:
            mode = 'RGBA' if image.mode == 'RGBA' else 'RGB'
            if image.mode != mode:
                image = image.convert(mode)
            surface = pygame.image.frombytes(image.tobytes(), image.size, mode)
            texture = Texture.from_surface(self.renderer, surface)
        except Exception:
            self.a.log.exception('GPU texture %s', image.size)
            texture = None
        self.textures[id(original)] = (original, texture)
        return texture

    def temporary(self, image):
        mode = 'RGBA' if image.mode == 'RGBA' else 'RGB'
        surface = pygame.image.frombytes(image.tobytes(), image.size, mode)
        return Texture.from_surface(self.renderer, surface)

    def sprite(self, image, left, top, width, height, opacity=1.0, blend='normal'):
        if left >= self.size[0] or top >= self.size[1] or left + width <= 0 or top + height <= 0:
            return
        texture = self.texture(image)
        if texture is None:
            return
        texture.blend_mode = self.modes.get(blend, pygame.BLENDMODE_BLEND)
        texture.alpha = max(0, min(255, round(255 * opacity)))
        texture.draw(dstrect=pygame.Rect(left, top, width, height))

    def tiles(self, image):
        hit = self.tile_cache.get(id(image))
        if hit is not None and hit[0] is image:
            return hit[1]
        if len(self.tile_cache) >= 2:
            self.tile_cache.clear()
        size = 4096
        mode = 'RGBA' if image.mode == 'RGBA' else 'RGB'
        pieces = []
        for top in range(0, image.height, size):
            for left in range(0, image.width, size):
                box = (left, top, min(image.width, left + size), min(image.height, top + size))
                piece = image.crop(box)
                surface = pygame.image.frombytes(piece.tobytes(), piece.size, mode)
                pieces.append((pygame.Rect(box[0], box[1], box[2] - box[0], box[3] - box[1]), Texture.from_surface(self.renderer, surface)))
        self.tile_cache[id(image)] = (image, pieces)
        return pieces

    def background(self, mid, box, sx, sy):
        scene = self.scene
        image = scene.bg_alpha.get(mid)
        if image is None:
            image = scene.backgrounds[mid]
        if image is None:
            return
        x0, y0, x1, y1 = box
        left = math.floor(x0)
        top = math.floor(y0)
        view = pygame.Rect(left, top, math.ceil(x1) - left, math.ceil(y1) - top)
        blend = pygame.BLENDMODE_BLEND if image.mode == 'RGBA' else pygame.BLENDMODE_NONE
        for rect, texture in self.tiles(image):
            area = view.clip(rect)
            if area.w <= 0 or area.h <= 0:
                continue
            dst = pygame.Rect(round((area.x - x0) * sx), round((area.y - y0) * sy), max(1, round(area.w * sx)), max(1, round(area.h * sy)))
            texture.blend_mode = blend
            texture.alpha = 255
            texture.draw(srcrect=area.move(-rect.x, -rect.y), dstrect=dst)

    def base(self, op):
        _, plain, mid, box, below, x, y, sx, sy = op
        self.renderer.draw_color = (34, 38, 46, 255)
        self.renderer.clear()
        for layer in below:
            if not layer.get('visible', True):
                continue
            if layer['kind'] == 'background':
                self.background(mid, box, sx, sy)
            else:
                self.layer(('layer', layer, x, y, sx, sy))

    def layer(self, op):
        _, layer, x, y, sx, sy = op
        scene = self.scene
        if layer.get('kind') != 'image' or not layer.get('visible', True):
            return
        data = scene.layer_frames(layer)
        if data is None:
            return
        frames, durations = data
        frame = scene.layer_frame(layer, frames, durations)
        scale = max(0.01, float(layer.get('scale', 1.0)))
        tile_w = frame.width * scale * sx
        tile_h = frame.height * scale * sy
        if tile_w < 2 or tile_h < 2:
            return
        k = float(layer.get('parallax', 1.0))
        t = scene.clock
        px = (layer.get('offset_x', 0.0) + layer.get('scroll_x', 0.0) * t - x * k) * sx
        py = (layer.get('offset_y', 0.0) + layer.get('scroll_y', 0.0) * t - y * k) * sy
        repeat = layer.get('repeat', 'none')
        rx = repeat in ('x', 'both')
        ry = repeat in ('y', 'both')
        if rx:
            px = px % tile_w - tile_w
        if ry:
            py = py % tile_h - tile_h
        width, height = self.size
        cols = max(1, math.ceil((width - px) / tile_w)) if rx else 1
        rows = max(1, math.ceil((height - py) / tile_h)) if ry else 1
        if cols * rows > 400:
            return
        opacity = max(0.0, min(1.0, float(layer.get('opacity', 1.0))))
        blend = layer.get('blend', 'normal')
        for row in range(rows):
            top = round(py + row * tile_h)
            dh = max(1, round(py + (row + 1) * tile_h) - top)
            for col in range(cols):
                left = round(px + col * tile_w)
                dw = max(1, round(px + (col + 1) * tile_w) - left)
                self.sprite(frame, left, top, dw, dh, opacity, blend)

    def shade(self, color, amount):
        renderer = self.renderer
        renderer.draw_blend_mode = pygame.BLENDMODE_BLEND
        renderer.draw_color = color + (max(0, min(255, round(255 * amount))),)
        renderer.fill_rect(pygame.Rect(0, 0, self.size[0], self.size[1]))

    def pictures(self, items):
        scene = self.scene
        for item in items:
            try:
                picture, entry = scene.media(item, self.size)
                pw, ph, px, py = scene.picture_geometry(item, picture, self.size)
            except Exception:
                self.a.log.exception('GPU picture')
                continue
            alpha = 1.0
            if item.get('transition', 'fade') == 'fade':
                age = max(0.0, time.monotonic() - item.get('shown_at', time.monotonic()))
                alpha = min(1.0, age / max(0.05, item.get('duration', 0.5)))
            self.sprite(picture, px, py, pw, ph, alpha)

    def overlay(self, plan, ops):
        key = tuple(('d', repr(op[1]), repr(op[2]), repr(op[3])) for op in ops)
        if key != self.overlay_key:
            canvas = Image.new('RGBA', self.size, (0, 0, 0, 0))
            for op in ops:
                self.scene.dialogue(canvas, plan['project'], op[1], op[2], op[3])
            box = canvas.getchannel('A').getbbox() or (0, 0, 1, 1)
            self.overlay_box = box
            self.overlay_texture = self.temporary(canvas.crop(box))
            self.overlay_texture.blend_mode = pygame.BLENDMODE_BLEND
            self.overlay_key = key
        box = self.overlay_box
        self.overlay_texture.draw(dstrect=pygame.Rect(box[0], box[1], box[2] - box[0], box[3] - box[1]))

    def render(self, plan):
        renderer = self.renderer
        pending = []
        drawn = False
        for op in plan['ops']:
            kind = op[0]
            if not drawn and kind in ('fade', 'flash', 'pictures', 'portraits', 'dialogue'):
                drawn = True
                self.draw_scene()
            if kind == 'base':
                self.base(op)
            elif kind == 'marks':
                renderer.draw_blend_mode = pygame.BLENDMODE_NONE
                renderer.draw_color = (245, 70, 70, 255)
                for left, top, right, bottom in op[1]:
                    renderer.draw_rect(pygame.Rect(left, top, right - left, bottom - top))
            elif kind == 'grid':
                renderer.draw_blend_mode = pygame.BLENDMODE_NONE
                renderer.draw_color = (100, 130, 150, 255)
                for x0, y0, x1, y1 in op[1]:
                    renderer.draw_line((x0, y0), (x1, y1))
            elif kind == 'put':
                image, left, top, width, height = op[1:6]
                if width * height <= 4000000 and image.size != (width, height):
                    image = self.scene.cache.sprite(image, (width, height))
                self.sprite(image, left, top, width, height, *op[6:])
            elif kind == 'actor':
                _, image, left, top, width, height, alpha = op
                if width * height <= 4000000 and image.size != (width, height):
                    image = self.scene.cache.sprite(image, (width, height))
                self.sprite(image, left, top, width, height, alpha)
            elif kind == 'layer':
                self.layer(op)
            elif kind == 'fade':
                self.shade((0, 0, 0), op[1])
            elif kind == 'flash':
                self.shade((255, 255, 255), op[1])
            elif kind == 'pictures':
                self.pictures(op[1])
            elif kind == 'portraits':
                for pic, left, top, pw, ph in op[1]:
                    self.sprite(pic, left, top, pw, ph, 1.0)
            elif kind == 'dialogue':
                pending.append(op)
        if not drawn:
            self.draw_scene()
        if pending:
            self.overlay(plan, pending)
        elif self.overlay_key is not None:
            self.overlay_key = None
            self.overlay_texture = None

    def view(self):
        base = self.a.project['camera_zoom']
        width, height = self.size
        return (960 / base / self.zoom, 960 * height / width / base / self.zoom)

    def zoom_by(self, factor):
        self.zoom = max(0.5, min(3.0, self.zoom * factor))

    def hud_scale(self):
        try:
            physical = self.window.size
            return max(1.0, min(physical[0] / self.size[0], physical[1] / self.size[1]))
        except Exception:
            return 1.0

    def hud_font_for(self, scale):
        size = max(14, round(17 * scale))
        fonts = self.__dict__.setdefault('hud_fonts', {})
        if size not in fonts:
            fonts[size] = pygame.font.SysFont('segoeui,arial,tahoma', size)
        return fonts[size]

    def draw_hud(self):
        if self.hud_font is None:
            return
        lines = []
        if self.hud_on and self.hud_stats:
            lines.append(self.hud_stats)
        if time.perf_counter() < self.hint_until:
            lines.append('F8 — запись экрана | F11 или Alt+Enter — полный экран | F3 — счётчик кадров | колесо или + / − — масштаб, 0 — сброс')
        scale = round(self.hud_scale(), 2)
        key = (tuple(lines), scale)
        if not lines:
            self.hud_key = None
            return
        if key != self.hud_key:
            try:
                font = self.hud_font_for(scale)
                shift = max(1, round(scale))
                pad = round(8 * scale)
                rendered = [(font.render(line, True, (255, 255, 255)), font.render(line, True, (0, 0, 0))) for line in lines]
                width = max(s[0].get_width() for s in rendered) + pad * 2 + shift
                height = sum(s[0].get_height() for s in rendered) + pad + shift
                surface = pygame.Surface((width, height), pygame.SRCALPHA)
                surface.fill((0, 0, 0, 175))
                top = pad // 2
                for light, dark in rendered:
                    surface.blit(dark, (pad + shift, top + shift))
                    surface.blit(light, (pad, top))
                    top += light.get_height()
                self.hud_texture = Texture.from_surface(self.renderer, surface)
                self.hud_texture.blend_mode = pygame.BLENDMODE_BLEND
                self.hud_box = (round(width / scale), round(height / scale))
                self.hud_key = key
            except Exception:
                self.a.log.exception('GPU hud')
                self.hud_font = None
                return
        self.hud_texture.draw(dstrect=pygame.Rect(8, 8, self.hud_box[0], self.hud_box[1]))

    def open_screen_recorder(self):
        try:
            if getattr(sys, 'frozen', False):
                command = [sys.executable, '--recorder']
            else:
                command = [sys.executable, str(BASE / 'main.py'), '--recorder']
            process = subprocess.Popen(command, cwd=str(Path(self.a.root)), creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
            self.a.log.info('Screen recorder started pid=%s command=%s', process.pid, command)
        except Exception:
            self.a.log.exception('Screen recorder')
            messagebox.showerror('Запись экрана', 'Не удалось открыть запись экрана. Смотри журнал.', parent=self.a.window)

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window.set_fullscreen(desktop=True)
        else:
            self.window.set_windowed()
        self.grab(self.fullscreen)

    def capture_frame(self):
        try:
            a = self.a
            width, height = self.size
            k = min(1.0, 480 / width)
            size = (max(2, round(width * k)), max(2, round(height * k)))
            return a.scene.draw(a.project, a.world.view_state(), size, view=self.view())
        except Exception:
            self.a.log.exception('GPU screenshot')
            return None

    def grab(self, on):
        if not on:
            clip_cursor(0)
        try:
            self.window.mouse_grab = bool(on)
        except Exception:
            try:
                pygame.event.set_grab(bool(on))
            except Exception:
                pass

    def set_fps_limit(self, value):
        self.fps_limit = value
        self.update_rate()

    def key_down(self, event):
        raw = key_name(event)
        menu = self.menu
        if menu is not None and menu.capturing is not None:
            menu.capture(raw)
            return
        key = menu.translate(raw) if menu is not None else raw
        if key is None:
            return
        if menu is not None and menu.bindings.inverse.get(raw) == 'inventory':
            if key not in self.keys and self.video is None:
                menu.inventory_shortcut()
                self.keys.add(key)
            return
        if raw == 'Return' and event.mod & pygame.KMOD_ALT:
            self.toggle_fullscreen()
            return
        first = key not in self.keys
        self.keys.add(key)
        world = self.a.world
        if self.video is not None:
            if first and key in ('space', 'Return', 'Escape'):
                self.stop_video()
            return
        menu_open = self.menu is not None and self.menu.active
        if menu_open:
            pass
        elif event.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
            self.zoom_by(1.1)
        elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.zoom_by(1 / 1.1)
        elif event.key in (pygame.K_0, pygame.K_KP_0):
            self.zoom = 1.0
        if not first:
            if menu_open and menu.capturing is None and (key in ('Left', 'Right', 'a', 'd') or (menu.screen == 'items' and key in ('Up', 'Down', 'w', 's'))):
                menu.key(key)
            return
        if key == 'f11' or (key == 'Return' and event.mod & pygame.KMOD_ALT):
            self.toggle_fullscreen()
        elif key == 'f8':
            self.open_screen_recorder()
        elif key == 'f3':
            self.hud_on = not self.hud_on
            self.hud_key = None
            if not self.hud_on:
                self.hud_stats = ''
        elif menu_open:
            self.menu.key(key)
        elif key == 'Escape' and world.choice_cancelable():
            world.cancel_choice()
        elif key == 'Escape' and world.scene_view is not None:
            world.close_scene()
        elif key == 'Escape' and self.menu is not None:
            self.keys.clear()
            self.menu.open('pause')
        elif key == 'Escape':
            if self.fullscreen:
                self.toggle_fullscreen()
            else:
                self.close()
        elif world.choice is not None and key in ('Up', 'Down', 'w', 's'):
            world.choice_step(-1 if key in ('Up', 'w') else 1)
        elif key in ('space', 'Return'):
            try:
                world.interact()
            except Exception:
                self.a.log.exception('GPU interact')

    def events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT or event.type == getattr(pygame, 'WINDOWCLOSE', -1):
                self.close()
                return
            if event.type == pygame.MOUSEMOTION:
                self.mouse_pos = tuple(event.pos)
                self.scene_hover()
                if self.menu is not None and self.menu.active and self.video is None:
                    if self.menu.dragging is not None:
                        self.menu.drag(self.mouse_pos, self.size)
                    else:
                        self.menu.hover(self.mouse_pos, self.size)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.mouse_pos = tuple(event.pos)
                self.scene_click()
                if self.menu is not None and self.menu.active and self.video is None:
                    self.menu.click(self.mouse_pos, self.size)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.menu is not None:
                    self.menu.release()
            elif event.type == pygame.MOUSEWHEEL and self.video is None and not (self.menu is not None and self.menu.active):
                self.zoom_by(1.1 ** event.y)
            elif event.type == pygame.MOUSEWHEEL and self.video is None and self.menu is not None and self.menu.active:
                self.menu.wheel(event.y, self.mouse_pos, self.size)
                self.menu.hover(self.mouse_pos, self.size)
            elif event.type == pygame.KEYDOWN:
                self.key_down(event)
            elif event.type == pygame.KEYUP:
                raw = key_name(event)
                self.keys.discard(self.menu.translate(raw) if self.menu is not None else raw)
            elif event.type == getattr(pygame, 'WINDOWFOCUSLOST', -1):
                self.keys.clear()
                self.focused = False
                self.grab(False)
            elif event.type == getattr(pygame, 'WINDOWFOCUSGAINED', -1):
                self.focused = True
                self.grab(self.fullscreen)
                self.clip_at = 0.0

    def resolution_options(self):
        out_w, out_h = self.a.project['output_size']
        try:
            screen_w, screen_h = pygame.display.get_desktop_sizes()[0]
        except Exception:
            screen_w, screen_h = out_w, out_h
        sizes = []
        for height in (540, 720, 900, 1080, 1200, 1440, 1800, 2160):
            width = round(height * out_w / out_h / 2) * 2
            if width <= 3840:
                sizes.append((width, height))
        return sizes

    def default_resolution(self):
        return self.base_size

    def set_resolution(self, width, height):
        self.size = (width, height)
        self.renderer.logical_size = (width, height)
        if not self.fullscreen:
            try:
                screen_w, screen_h = pygame.display.get_desktop_sizes()[0]
                ratio = min(1.0, (screen_w - 40) / width, (screen_h - 120) / height)
            except Exception:
                ratio = 1.0
            self.window.size = (max(320, int(width * ratio)), max(180, int(height * ratio)))
        self.overlay_key = None
        self.menu_key = None
        self.hud_key = None

    def toggle_hud(self):
        self.hud_on = not self.hud_on
        self.hud_key = None
        if not self.hud_on:
            self.hud_stats = ''

    def draw_fx(self, fx):
        alpha = fx['alpha']
        if alpha <= 0:
            return
        renderer = self.renderer
        area = pygame.Rect(0, 0, self.size[0], self.size[1])
        renderer.draw_blend_mode = pygame.BLENDMODE_BLEND
        if fx['effect'] == 'noise':
            renderer.draw_color = (0, 0, 0, int(255 * alpha * 0.5))
            renderer.fill_rect(area)
            if not self.noise_textures:
                for _ in range(6):
                    texture = self.temporary(Image.effect_noise((192, 108), 90).convert('RGB'))
                    texture.blend_mode = pygame.BLENDMODE_BLEND
                    self.noise_textures.append(texture)
            texture = self.noise_textures[int(time.perf_counter() * 24) % 6]
            texture.alpha = int(255 * min(1.0, alpha * 0.9))
            texture.draw(dstrect=area)
            return
        from engine.menu_view import rgb
        color = (255, 255, 255) if fx['effect'] == 'flash' else rgb(fx['color'])
        renderer.draw_color = color + (int(255 * alpha),)
        renderer.fill_rect(area)

    def draw_menu_background(self):
        renderer = self.renderer
        renderer.draw_blend_mode = pygame.BLENDMODE_NONE
        menu = self.menu
        if not menu.animated():
            renderer.draw_color = (0, 0, 0, 255)
            renderer.clear()
            return
        from engine.menu_view import rgb
        bg = menu.cfg['background']
        renderer.draw_color = rgb(bg['color']) + (255,)
        renderer.clear()
        index, picture = menu.background_frame()
        key = (bg['file'], index)
        texture = self.bg_textures.get(key)
        if texture is None:
            if len(self.bg_textures) > 40:
                self.bg_textures.clear()
            texture = self.temporary(picture)
            self.bg_textures[key] = texture
        src, dst = menu.view.fit_rects(picture.size, self.size, bg.get('fit', 'auto'))
        texture.blend_mode = pygame.BLENDMODE_NONE
        texture.draw(srcrect=pygame.Rect(*src), dstrect=pygame.Rect(*dst))

    def scene_hover(self):
        world = self.a.world
        if world.scene_view is None or (self.menu is not None and self.menu.active):
            return
        hand = world.scene_hover(self.mouse_pos, self.size) is not None
        if hand != getattr(self, 'scene_hand', False):
            self.scene_hand = hand
            try:
                pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW)
            except Exception:
                pass

    def scene_click(self):
        world = self.a.world
        if world.scene_view is None or (self.menu is not None and self.menu.active):
            return
        try:
            world.scene_click(self.mouse_pos, self.size)
        except Exception:
            self.a.log.exception('GPU scene click')

    def draw_scene(self):
        world = self.a.world
        view = world.scene_view
        active = view is not None
        if active != getattr(self, 'scene_shown', False):
            self.scene_shown = active
            try:
                if active:
                    pygame.mouse.set_visible(True)
                else:
                    pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_ARROW)
                    self.menu_cursor()
            except Exception:
                pass
        if not active:
            return
        try:
            from engine import hotspots
            cmd = view['cmd']
            background = hotspots.load(cmd.get('background'))
            self.shade((0, 0, 0), 1.0)
            if background is None:
                return
            f, ox, oy, pw, ph = hotspots.geometry(background, self.size)
            self.sprite(background, ox, oy, pw, ph, 1.0)
            hover = None if view.get('paused') else view.get('hover')
            for index in hotspots.visible(cmd, world.flags, world.self_flags, view['key']):
                layer = cmd['layers'][index]
                img = hotspots.load(layer.get('file'))
                if img is None:
                    continue
                x, y, w, h = hotspots.layer_box(layer, img, f, ox, oy)
                mode = layer.get('highlight', 'outline')
                if index == hover and mode != 'none':
                    shown, pad = hotspots.highlighted(img, mode, max(2, round(3 / f)))
                    k = w / img.width
                    self.sprite(shown, x - round(pad * k), y - round(pad * k), round(shown.width * k), round(shown.height * k), 1.0)
                else:
                    self.sprite(img, x, y, w, h, 1.0)
        except Exception:
            self.a.log.exception('GPU scene')


    def menu_cursor(self):
        try:
            menu = self.menu
            custom = menu is not None and menu.has_cursor()
            pygame.mouse.set_visible(not (menu is not None and (custom or not menu.active)))
            if menu is not None and menu.active:
                pygame.key.set_repeat(400, 45)
            else:
                pygame.key.set_repeat()
        except Exception:
            pass

    def draw_menu(self):
        menu = self.menu
        key = (menu.version, self.size)
        if key != self.menu_key or self.menu_texture is None:
            self.menu_texture = self.temporary(menu.render(self.size))
            self.menu_texture.blend_mode = pygame.BLENDMODE_BLEND
            self.menu_key = key
        self.menu_texture.draw(dstrect=pygame.Rect(0, 0, self.size[0], self.size[1]))
        sprite = menu.cursor_sprite(self.size)
        if sprite is not None:
            image, hot = sprite
            if self.cursor_image is not image:
                self.cursor_image = image
                self.cursor_texture = self.temporary(image)
                self.cursor_texture.blend_mode = pygame.BLENDMODE_BLEND
            x, y = self.mouse_pos
            try:
                self.cursor_texture.draw(dstrect=pygame.Rect(x - hot[0], y - hot[1], image.width, image.height))
            except Exception:
                self.cursor_image = None
                self.cursor_texture = None  # recreate

    def recover_textures(self):
        import sys
        text = str(sys.exc_info()[1]).lower()
        if 'texture' not in text:
            return False
        now = time.perf_counter()
        recent = [t for t in getattr(self, '_texture_resets', []) if now - t < 10.0]
        if len(recent) >= 3:
            return False
        recent.append(now)
        self._texture_resets = recent
        self.a.log.warning('Textures invalid (%s); recreating', text)
        for name in ('textures', 'tile_cache', 'bg_textures'):
            getattr(self, name).clear()
        self.noise_textures = []
        for name in ('overlay_texture', 'menu_texture', 'cursor_texture', 'hud_texture'):
            setattr(self, name, None)
        for name in ('overlay_key', 'menu_key', 'hud_key', 'cursor_image'):
            setattr(self, name, None)
        return True

    def lock_editor(self, locked):
        try:
            self.a.window.attributes('-disabled', bool(locked))
        except Exception:
            pass

    def close(self):
        if not self.running:
            return
        self.running = False
        self.lock_editor(False)
        self.grab(False)
        if self.menu is not None:
            self.menu.shutdown()
        try:
            from engine.music import jukebox
            jukebox.shutdown()
        except Exception:
            pass
        try:
            pygame.mouse.set_visible(True)
            pygame.key.set_repeat()
        except Exception:
            pass
        if self.timer:
            try:
                ctypes.windll.winmm.timeEndPeriod(1)
            except Exception:
                pass
            self.timer = False
        self.stop_video(finish=False)
        try:
            self.a.world.video_callback = self.old_video_callback
        except Exception:
            pass
        try:
            self.textures.clear()
            self.tile_cache.clear()
            self.window.destroy()
            pygame.display.quit()
        except Exception:
            pass
        self.a.log.info('GPU window closed')

    def tick(self):
        if not self.running:
            return
        started = time.perf_counter()
        wait = self.due - started
        if wait > 0:
            if wait > 0.0025:
                time.sleep(wait - 0.0025)
            while time.perf_counter() < self.due:
                pass
            started = time.perf_counter()
        dt = min(0.25, max(0, started - self.last))
        self.last = started
        if started >= self.rate_check:
            self.update_rate()
        try:
            self.events()
            if not self.running:
                return
            if self.fullscreen and self.focused and started >= self.clip_at:
                clip_cursor(self.hwnd or ctypes.windll.user32.FindWindowW(None, 'Игра'))
                self.clip_at = started + 0.5
            if self.video is not None:
                if self.video['ended'].is_set():
                    self.stop_video()
                elif time.perf_counter() - self.video.get('started', 0.0) < 6.0:
                    from engine.video_player import apply_volume_now
                    apply_volume_now(self.video['player'])
                self.last = time.perf_counter()
                self.a.window.after(30, self.tick)
                return
            a = self.a
            menu = self.menu
            fx = menu.advance() if menu is not None else None
            if a.world.save_request is not None:
                request = a.world.save_request
                if menu is None:
                    a.world.save_request = None
                elif not menu.active and menu.trans is None:
                    a.world.save_request = None
                    menu.save_point(request)
            showing = menu is not None and menu.active
            if showing != self.menu_shown:
                self.menu_shown = showing
                self.keys.clear()
                self.last = time.perf_counter()
                dt = 0.0
                self.menu_cursor()
            if not showing:
                a.world.update(self.keys, dt, a.scene.size(a.project, a.world.map_id), a.collisions.get())
            planned = time.perf_counter()
            if showing and menu.opaque():
                built = time.perf_counter()
                self.draw_menu_background()
            else:
                plan = self.scene.plan(a.project, a.world.view_state(), self.size, view=self.view())
                built = time.perf_counter()
                self.renderer.draw_blend_mode = pygame.BLENDMODE_NONE
                self.render(plan)
            if showing and menu.want_shot and not menu.opaque():
                menu.set_shot(self.capture_frame())
            elif menu is not None and menu.auto_pending is not None and not showing:
                menu.set_shot(self.capture_frame())
                menu.auto_save()
            if showing:
                self.draw_menu()
            if fx is not None:
                self.draw_fx(fx)
            self.draw_hud()
            drawn = time.perf_counter()
            self.renderer.present()
            if self.hidden:
                self.hidden = False
                self.window.show()
                try:
                    self.window.focus()
                except Exception:
                    pass
                if self.settings.get('fullscreen', False):
                    self.toggle_fullscreen()
            done = time.perf_counter()
            self.stat_world += planned - started
            self.stat_plan += built - planned
            self.stat_draw += drawn - built
            self.stat_present += done - drawn
            self.stat_frames += 1
            if done - self.stat_time >= 1.0:
                if self.hud_on:
                    n = max(1, self.stat_frames)
                    text = '%d к/с (экран %d Гц) | мир %.1f | план %.1f | рисов. %.1f | показ %.1f мс' % (self.stat_frames / (done - self.stat_time), self.rate, self.stat_world / n * 1000, self.stat_plan / n * 1000, self.stat_draw / n * 1000, self.stat_present / n * 1000)
                    self.hud_stats = text
                    self.hud_key = None
                self.stat_time = done
                self.stat_frames = 0
                self.stat_plan = 0.0
                self.stat_draw = 0.0
                self.stat_world = 0.0
                self.stat_present = 0.0
        except Exception:
            if self.recover_textures():
                self.a.window.after_idle(self.tick)
                return
            self.a.log.exception('GPU window')
            self.close()
            return
        self.due = max(self.due + self.frame_time, started)
        self.a.window.after_idle(self.tick)
