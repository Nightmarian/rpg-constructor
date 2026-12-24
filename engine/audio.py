import os
import sys
import threading
import time
import traceback

try:
    import numpy as np
except Exception:
    np = None
try:
    import miniaudio
except Exception:
    miniaudio = None

RATE = 44100
CHANNELS = 2
BUFFER_MSEC = 100
MAX_VOICES = 24
MUSIC_CACHE = 2
SFX_CACHE = 64
FIRST_CALLBACK_WAIT = 1.5


def log(text):
    try:
        from engine.music import log as write
        write(text)
    except Exception:
        pass


def forced_pygame():
    """Принудительно использовать pygame: переменная RPGC_AUDIO=pygame или файл pygame_audio.flag рядом с logs."""
    if os.environ.get('RPGC_AUDIO', '').lower() == 'pygame':
        return True
    folder = os.environ.get('RPGC_LOG_DIR')
    if folder:
        return os.path.isfile(os.path.join(os.path.dirname(folder), 'pygame_audio.flag'))
    return False


def available():
    return np is not None and miniaudio is not None and not forced_pygame()


class Voice:
    __slots__ = ('data', 'pos', 'loop', 'gain', 'last', 'paused', 'done')

    def __init__(self, data, loop, gain):
        self.data = data
        self.pos = 0
        self.loop = loop
        self.gain = float(gain)
        self.last = float(gain)
        self.paused = False
        self.done = False


class Mixer:
    """Смешивает голоса в 16-битный стерео-поток. Громкость дробная, без ступеней по 1/128."""

    def __init__(self):
        self.lock = threading.Lock()
        self.voices = []
        self.device = None
        self.errors = 0
        self.rendered = 0

    def play(self, data, loop=False, gain=1.0):
        voice = Voice(data, loop, gain)
        with self.lock:
            if len(self.voices) >= MAX_VOICES:
                for old in self.voices:
                    if not old.loop:
                        self.voices.remove(old)
                        break
            self.voices.append(voice)
        return voice

    def stop(self, voice):
        if voice is None:
            return
        with self.lock:
            if voice in self.voices:
                self.voices.remove(voice)

    def render(self, frames):
        self.rendered += 1
        out = np.zeros((frames, CHANNELS), np.float32)
        with self.lock:
            voices = list(self.voices)
        finished = []
        for voice in voices:
            if voice.done:
                finished.append(voice)
                continue
            if voice.paused:
                voice.last = 0.0
                continue
            data = voice.data
            total = len(data)
            if total == 0:
                voice.done = True
                finished.append(voice)
                continue
            pos = voice.pos
            if voice.loop:
                chunk = np.empty((frames, CHANNELS), np.int16)
                filled = 0
                while filled < frames:
                    take = min(frames - filled, total - pos)
                    chunk[filled:filled + take] = data[pos:pos + take]
                    filled += take
                    pos += take
                    if pos >= total:
                        pos = 0
            else:
                take = min(frames, total - pos)
                chunk = data[pos:pos + take]
                pos += take
                if pos >= total:
                    voice.done = True
                    finished.append(voice)
            voice.pos = pos
            count = len(chunk)
            target = voice.gain
            start = voice.last
            if abs(target - start) < 1e-7:
                out[:count] += chunk * np.float32(target / 32768.0)
            else:
                ramp = np.linspace(start, target, count, dtype=np.float32)[:, None] / np.float32(32768.0)
                out[:count] += chunk * ramp
            voice.last = target
        if finished:
            with self.lock:
                for voice in finished:
                    if voice in self.voices:
                        self.voices.remove(voice)
        np.clip(out, -1.0, 1.0, out=out)
        return (out * 32767.0).astype(np.int16)

    def _generator(self):
        frames = yield b''
        while True:
            try:
                chunk = self.render(frames)
            except Exception:
                self.errors += 1
                if self.errors < 5:
                    log('ОШИБКА mixer.render: ' + traceback.format_exc())
                chunk = np.zeros((frames, CHANNELS), np.int16)
            frames = yield chunk

    def start(self):
        if self.device is not None:
            return
        device = miniaudio.PlaybackDevice(output_format=miniaudio.SampleFormat.SIGNED16, nchannels=CHANNELS, sample_rate=RATE, buffersize_msec=BUFFER_MSEC)
        stream = self._generator()
        next(stream)
        device.start(stream)
        self.device = device

    def close(self):
        device = self.device
        self.device = None
        with self.lock:
            self.voices.clear()
        if device is not None:
            try:
                device.close()
            except Exception:
                log('ОШИБКА закрытия устройства: ' + traceback.format_exc())


_mixer = None
_broken = False
_guard = threading.Lock()
_music_cache = []
_sfx_cache = {}


def engine():
    """Возвращает работающий микшер или None (тогда используется pygame)."""
    global _mixer, _broken
    if _broken or not available():
        return None
    with _guard:
        if _mixer is None:
            _mixer = Mixer()
        if _mixer.device is None:
            try:
                try:
                    backends = sorted(b.name for b in miniaudio.get_enabled_backends())
                    log('miniaudio: версия библиотеки %s, бэкенды %s, Python %s' % (miniaudio.lib_version(), backends, sys.version.split()[0]))
                except Exception:
                    pass
                _mixer.start()
                waited = 0.0
                while _mixer.rendered == 0 and waited < FIRST_CALLBACK_WAIT:
                    time.sleep(0.02)
                    waited += 0.02
                if _mixer.rendered == 0:
                    raise RuntimeError('устройство не запросило звук за %.1f с' % FIRST_CALLBACK_WAIT)
                log('miniaudio: устройство запущено (%d Гц, буфер %d мс), первый запрос звука через %.2f с' % (RATE, BUFFER_MSEC, waited))
            except Exception:
                _broken = True
                broken = _mixer
                _mixer = None
                try:
                    broken.close()
                except Exception:
                    pass
                log('miniaudio: НЕ запустился, используем pygame: ' + traceback.format_exc())
                return None
        return _mixer


def release():
    global _mixer
    with _guard:
        mixer = _mixer
        _mixer = None
    if mixer is not None:
        mixer.close()
        log('miniaudio: устройство закрыто')


def decode(file):
    """Файл -> int16 массив (кадры, 2) на частоте RATE или None."""
    if not available():
        return None
    for attempt in (0, 1):
        path = file
        if attempt == 1:
            try:
                from engine.menu import convert_audio
                path = convert_audio(file)
            except Exception:
                path = None
            if not path:
                break
        try:
            with open(path, 'rb') as handle:
                raw = handle.read()
            sound = miniaudio.decode(raw, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=CHANNELS, sample_rate=RATE)
            samples = np.frombuffer(sound.samples, dtype=np.int16)
            return samples.reshape(-1, CHANNELS)
        except Exception:
            if attempt == 0:
                log('miniaudio: не открыл %s, пробую через ffmpeg' % os.path.basename(file))
            else:
                log('miniaudio: не получилось декодировать %s: %s' % (os.path.basename(file), traceback.format_exc()))
    return None


def music_data(file):
    key = os.path.normcase(os.path.abspath(file))
    for item in _music_cache:
        if item[0] == key:
            _music_cache.remove(item)
            _music_cache.insert(0, item)
            return item[1]
    data = decode(file)
    if data is None:
        return None
    _music_cache.insert(0, (key, data))
    del _music_cache[MUSIC_CACHE:]
    return data


def play_sfx(file, volume):
    """Играет короткий звук с дробной громкостью. False - если не получилось (тогда pygame)."""
    mixer = engine()
    if mixer is None:
        return False
    key = os.path.normcase(os.path.abspath(file))
    data = _sfx_cache.get(key)
    if data is False:
        return False
    if data is None:
        data = decode(file)
        if data is None:
            _sfx_cache[key] = False
            return False
        if len(_sfx_cache) >= SFX_CACHE:
            _sfx_cache.clear()
        _sfx_cache[key] = data
    mixer.play(data, False, max(0.0, min(1.0, volume)))
    return True
