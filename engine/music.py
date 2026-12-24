import os
import threading
import time
import traceback

FADE_OUT = 1.2
FADE_IN = 0.5
CURVE = 1.5
MAX_FADE = 10.0
CLOSE_FADE = 1.0
STEP = 0.03

_T0 = time.monotonic()
_log_file = None


def log(text):
    global _log_file
    try:
        if _log_file is None:
            folder = os.environ.get('RPGC_LOG_DIR') or os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'RPG-Constructor')
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, 'music.log')
            if os.path.isfile(path) and os.path.getsize(path) > 300000:
                os.remove(path)
            _log_file = open(path, 'a', encoding='utf-8')
            _log_file.write('\n=== запуск %s ===\n' % time.strftime('%d.%m.%Y %H:%M:%S'))
        _log_file.write('%8.2f  %s\n' % (time.monotonic() - _T0, text))
        _log_file.flush()
    except Exception:
        pass


def path_key(file):
    return os.path.normcase(os.path.abspath(file))


def short(file):
    return os.path.basename(file) if file else '(тишина)'


def place_music(world):
    """Что просит текущая локация: None - не менять, '' - тишина, иначе путь к файлу."""
    m = world.map
    if m.get('music_stop'):
        return ''
    file = m.get('music') or ''
    return file if file else None


class PygameBackend:
    """Запасной вариант: громкость целыми ступенями 0..128 (ограничение SDL_mixer)."""
    name = 'pygame'

    def open(self, file):
        from engine.menu import mixer, convert_audio
        pygame = mixer()
        try:
            pygame.mixer.music.load(file)
        except Exception:
            log('load: pygame не открыл файл, конвертирую через ffmpeg')
            converted = convert_audio(file)
            if not converted:
                raise
            pygame.mixer.music.load(converted)
        pygame.mixer.music.set_volume(0.0)
        pygame.mixer.music.play(-1)
        return True

    def volume(self, value):
        import pygame
        if pygame.mixer.get_init():
            value = max(0.0, min(1.0, value))
            if value > 0:
                value = max(value, 1 / 128)
            pygame.mixer.music.set_volume(value)

    def pause(self, on):
        import pygame
        if pygame.mixer.get_init():
            if on:
                pygame.mixer.music.pause()
            else:
                pygame.mixer.music.unpause()

    def close(self):
        import pygame
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
            try:
                pygame.mixer.music.unload()
            except Exception:
                pass


class MiniBackend:
    """Основной вариант: miniaudio + свой микшер, громкость дробная."""
    name = 'miniaudio'

    def __init__(self):
        self.voice = None

    def open(self, file):
        from engine import audio
        mixer = audio.engine()
        if mixer is None:
            raise RuntimeError('miniaudio недоступен')
        data = audio.music_data(file)
        if data is None:
            raise RuntimeError('не удалось декодировать файл')
        self.voice = mixer.play(data, True, 0.0)
        return True

    def volume(self, value):
        if self.voice is not None:
            self.voice.gain = max(0.0, min(1.0, float(value)))

    def pause(self, on):
        if self.voice is not None:
            self.voice.paused = bool(on)

    def close(self):
        from engine import audio
        voice, self.voice = self.voice, None
        mixer = audio._mixer
        if voice is not None and mixer is not None:
            mixer.stop(voice)


class Jukebox:

    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._backend = None
        self._preferred = None
        self.enabled = False
        self._closing = False
        self._close_until = 0.0
        self._menu = None
        self._place = ''
        self._current = ''
        self._current_key = ''
        self._failed = ''
        self._gain = 0.0
        self.fade_out = FADE_OUT
        self.fade_in = FADE_IN
        self._hold = False
        self._paused = False
        self._last_target = None
        self._last_vol = None
        self._last_report = 0.0

    def _choose_backend(self):
        try:
            from engine import audio
            if audio.available() and audio.engine() is not None:
                return MiniBackend()
        except Exception:
            log('выбор бэкенда: ' + traceback.format_exc())
        return PygameBackend()

    def enable(self):
        with self._lock:
            if self.enabled:
                return
            self.enabled = True
            if self._closing and self._thread is not None and self._thread.is_alive():
                self._closing = False
                log('enable: продолжаем прежний поток')
                return
            self._closing = False
            self._stop.clear()
        self._backend = self._choose_backend()
        self._preferred = self._backend
        log('enable: новый поток, звук через %s' % self._backend.name)
        self._thread = threading.Thread(target=self._run, name='music', daemon=True)
        self._thread.start()

    def shutdown(self, fade=True):
        with self._lock:
            if not self.enabled and not self._closing:
                return
            self.enabled = False
            self._closing = True
            self._close_until = time.monotonic() + CLOSE_FADE + 2.0
            alive = self._thread is not None and self._thread.is_alive()
        log('shutdown fade=%s alive=%s current=%s' % (fade, alive, short(self._current)))
        if fade and alive and self._current:
            return
        self._finish()

    def _release_device(self):
        if self._preferred is not None and self._preferred.name == 'miniaudio':
            try:
                from engine import audio
                audio.release()
            except Exception:
                log('ОШИБКА release: ' + traceback.format_exc())

    def _finish(self):
        self._stop.set()
        thread = self._thread
        self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        self._unload()
        self._closing = False
        self._release_device()

    def set_hold(self, value):
        with self._lock:
            value = bool(value)
            if value == self._hold:
                return
            self._hold = value
        log('музыка на паузе (видео): %s' % value)

    def set_menu(self, file):
        with self._lock:
            value = None if file is None else (file if file and os.path.isfile(file) else '')
            if value != self._menu:
                log('меню просит: %s' % ('(не вмешивается)' if value is None else short(value)))
            self._menu = value

    def set_place(self, file, reset=False):
        with self._lock:
            if file is None:
                value = '' if reset else self._place
            else:
                value = file if file and os.path.isfile(file) else ''
                if file and not value:
                    log('файл локации не найден: %s' % file)
            if value != self._place:
                log('локация просит: %s' % short(value))
            self._place = value

    def set_fades(self, out=None, inn=None):
        def clean(value, default):
            if type(value) in (int, float) and 0 <= value <= MAX_FADE:
                return float(value)
            return default
        with self._lock:
            self.fade_out = clean(out, FADE_OUT)
            self.fade_in = clean(inn, FADE_IN)

    def target(self):
        with self._lock:
            if self._closing:
                return ''
            return self._place if self._menu is None else self._menu

    def _run(self):
        last = time.monotonic()
        while not self._stop.wait(STEP):
            now = time.monotonic()
            dt = min(0.2, now - last)
            last = now
            try:
                self.step(dt)
            except Exception:
                log('ОШИБКА в step: ' + traceback.format_exc())
            if self._closing and (not self._current or now > self._close_until):
                self._unload()
                self._closing = False
                self._thread = None
                self._release_device()
                log('поток завершён после затухания')
                return

    def step(self, dt):
        want = self.target()
        key = path_key(want) if want else ''
        if want != self._last_target:
            self._last_target = want
            log('цель: %s (играет: %s)' % (short(want), short(self._current)))
        if key != self._failed:
            self._failed = ''
        fade_out = CLOSE_FADE if self._closing else self.fade_out
        if self._closing and self._paused:
            self._unload()
        if self._hold and not self._closing:
            if self._current:
                self._gain = max(0.0, self._gain - dt / max(0.01, self.fade_out))
                if self._gain <= 0.0 and not self._paused:
                    self._pause(True)
                    log('на паузе: %s' % short(self._current))
            self._volume()
            return
        if self._paused:
            if want and key == self._current_key and self._current:
                self._pause(False)
                log('продолжаю с того же места: %s' % short(self._current))
            else:
                self._unload()
        if want and key == self._current_key and self._current:
            self._gain = min(1.0, self._gain + dt / max(0.01, self.fade_in))
        else:
            self._gain = max(0.0, self._gain - dt / max(0.01, fade_out))
            if self._gain <= 0.0:
                if self._current:
                    log('затухание закончено, выгружаю %s' % short(self._current))
                    self._unload()
                if want and key != self._failed:
                    self._load(want, key)
        self._volume()

    def _volume(self):
        if not self._current or self._backend is None:
            return
        try:
            from engine.menu import level, LEVELS
            volume = max(0.0, min(1.0, level('music') * self._gain ** CURVE))
            self._backend.volume(volume)
            now = time.monotonic()
            changed = self._last_vol is None or abs(volume - self._last_vol) > 0.02
            if changed and now - self._last_report > 0.25:
                self._last_vol = volume
                self._last_report = now
                log('громкость: %.4f (gain %.2f, master %.2f, music %.2f, level %.4f)' % (volume, self._gain, LEVELS.get('master', -1), LEVELS.get('music', -1), level('music')))
        except Exception:
            log('ОШИБКА громкости: ' + traceback.format_exc())

    def _load(self, file, key):
        started = time.monotonic()
        try:
            if self._preferred is None:
                self._preferred = self._choose_backend()
            self._backend = self._preferred
            self._backend.open(file)
        except Exception:
            log('ОШИБКА загрузки %s (%s): %s' % (file, self._preferred.name if self._preferred else '?', traceback.format_exc()))
            self._backend = None
            if self._preferred is not None and self._preferred.name != 'pygame':
                try:
                    fallback = PygameBackend()
                    fallback.open(file)
                    self._backend = fallback
                    log('запасной вариант для этой дорожки: pygame')
                except Exception:
                    log('ОШИБКА запасного варианта: ' + traceback.format_exc())
            if self._backend is None:
                self._failed = key
                return
        if self._stop.is_set():
            self._backend.close()
            return
        self._current = file
        self._current_key = key
        self._gain = 0.0
        self._last_vol = None
        log('играет: %s (подготовка %.2f с, %s)' % (short(file), time.monotonic() - started, self._backend.name))

    def _pause(self, on):
        self._paused = bool(on)
        try:
            if self._backend is not None:
                self._backend.pause(on)
        except Exception:
            log('ОШИБКА паузы: ' + traceback.format_exc())

    def _unload(self):
        self._paused = False
        self._current = ''
        self._current_key = ''
        self._gain = 0.0
        try:
            if self._backend is not None:
                self._backend.close()
        except Exception:
            pass


jukebox = Jukebox()
