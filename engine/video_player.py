import os
import sys
import shutil
import logging
import tkinter as tk
from pathlib import Path

log = logging.getLogger('rpg')

def prepare_vlc():
    base = Path(__file__).resolve().parent.parent
    candidates = [
        Path(sys.executable).resolve().parent / 'vlc',
        base / 'vlc',
        base / 'VLC',
        base / 'VLCPortable',
        base / 'vlc-3.0.21',
        Path(os.environ.get('PROGRAMFILES', 'C:\\Program Files')) / 'VideoLAN' / 'VLC',
        Path(os.environ.get('PROGRAMFILES(X86)', 'C:\\Program Files (x86)')) / 'VideoLAN' / 'VLC',
        Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'VideoLAN' / 'VLC',
        Path(os.environ.get('PROGRAMFILES', 'C:\\Program Files')) / 'VLC',
    ]
    exe = shutil.which('vlc.exe')
    if exe:
        candidates.append(Path(exe).resolve().parent)
    vlc_folder = None
    for folder in candidates:
        try:
            if folder.exists() and (folder / 'libvlc.dll').exists():
                vlc_folder = folder
                break
        except Exception:
            pass
    if not vlc_folder:
        searched = '\n'.join(('  ' + str(p)) for p in candidates)
        log.error('VLC not found. Searched:\n' + searched)
        raise RuntimeError('VLC не найден. Установи VLC Media Player и перезапусти программу.\n\nПроверены:\n' + searched)
    log.info('Using VLC: ' + str(vlc_folder))
    if hasattr(os, 'add_dll_directory'):
        os.add_dll_directory(str(vlc_folder))
    os.environ['PATH'] = str(vlc_folder) + os.pathsep + os.environ.get('PATH', '')
    previous = os.getcwd()
    os.chdir(vlc_folder)
    try:
        import vlc
    finally:
        os.chdir(previous)
    return vlc

def apply_volume(player, window=None):
    def set_now():
        try:
            from engine.menu import level
            volume = level('video')
            player.audio_set_volume(max(1, int(round(volume * 100))) if volume > 0 else 0)
        except Exception:
            pass
    set_now()
    if window is not None:
        for delay in (200, 800, 1600, 3000):
            try:
                window.after(delay, set_now)
            except Exception:
                pass


def apply_volume_now(player):
    try:
        from engine.menu import level
        volume_now = level('video')
        target = max(1, int(round(volume_now * 100))) if volume_now > 0 else 0
        if player.audio_get_volume() != target:
            player.audio_set_volume(target)
    except Exception:
        pass


def video_size(vlc, media, file):
    try:
        import imageio.v2 as imageio
        reader = imageio.get_reader(str(file))
        try:
            size = reader.get_meta_data().get('size')
        finally:
            reader.close()
        if size and size[0] and size[1]:
            return int(size[0]), int(size[1])
    except Exception:
        log.exception('Video size (imageio)')
    try:
        media.parse()
        for track in media.tracks_get() or []:
            if track.type == vlc.TrackType.video:
                holder = getattr(track, 'video', None)
                if holder is None:
                    holder = track.u.video
                video = holder.contents if hasattr(holder, 'contents') else holder
                if video.width and video.height:
                    return int(video.width), int(video.height)
    except Exception:
        log.exception('Video size (vlc)')
    return None

def apply_fit(vlc, player, media, mode, size, file=None):
    try:
        w, h = size
        found = None
        if mode == 'auto':
            mode = 'fit'
            found = video_size(vlc, media, file)
            if found:
                ratio = (found[0] / found[1]) / (w / h)
                if abs(ratio - 1.0) <= 0.15:
                    mode = 'cover'
        if mode == 'cover':
            player.video_set_crop_geometry(f'{w}:{h}')
        elif mode == 'stretch':
            player.video_set_aspect_ratio(f'{w}:{h}')
        log.info('Video fit mode=%s video=%s window=%s', mode, found, (w, h))
    except Exception:
        log.exception('Video fit')

class VideoWindow:

    def __init__(self, app, file, on_close, parent=None, canvas=None, controller=None, fit='auto'):
        self.app = app
        self.on_close = on_close
        self.closed = False
        self.controller = controller
        vlc = prepare_vlc()
        self.instance = vlc.Instance()
        self.player = self.instance.media_player_new()
        width, height = app.project['output_size']
        if parent is not None:
            self.window = parent
            self.canvas = canvas or parent.canvas
            if self.controller:
                self.controller.video_active = True
            self.window.update_idletasks()
            if hasattr(self.player, 'set_hwnd'):
                self.player.set_hwnd(self.canvas.winfo_id())
        else:
            self.window = tk.Toplevel(app.window)
            self.window.title('Видео')
            self.window.geometry(f'{width}x{height}')
            self.window.resizable(False, False)
            self.window.configure(background='black')
            self.window.protocol('WM_DELETE_WINDOW', self.close)
            self.window.focus_set()
            self.window.update_idletasks()
            if hasattr(self.player, 'set_hwnd'):
                self.player.set_hwnd(self.window.winfo_id())
        media = self.instance.media_new(str(file))
        self.player.set_media(media)
        apply_fit(vlc, self.player, media, fit, (width, height), file)
        self.player.event_manager().event_attach(vlc.EventType.MediaPlayerEndReached, lambda event: app.window.after(0, self.close))
        self.player.play()
        apply_volume(self.player, app.window)

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.player.stop()
        except Exception:
            pass
        try:
            if hasattr(self.player, 'set_hwnd'):
                self.player.set_hwnd(0)
        except Exception:
            pass
        if self.controller:
            self.controller.video_active = False
            self.controller.canvas.focus_set()
        callback = self.on_close
        self.on_close = None
        if callback:
            callback()
