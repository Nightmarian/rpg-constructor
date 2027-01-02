import os
import time
from PIL import Image
from engine.bindings import Bindings, ACTIONS, RESERVED
from engine.menu_view import MenuView, SETTINGS_SCREENS, rgb
from engine.saves import SLOTS

PER_PAGE = 6
PAGES = (SLOTS + PER_PAGE - 1) // PER_PAGE
from project.menu_config import ensure

_sounds = {}
_video = {'sound': None}
LEVELS = {'master': 1.0, 'music': 1.0, 'sfx': 1.0, 'ui': 1.0, 'video': 1.0}
VOLUME_KEYS = ('master', 'music', 'sfx', 'ui', 'video', 'voice')
FPS_CHOICES = [0, 30, 60, 90, 120, 144, 165, 240, -1]
VOLUME_CURVE = 1.5


def fps_text(value):
    return 'Авто' if value == 0 else ('Без лимита' if value == -1 else str(value))


MASTER_RANGE_DB = 20
PART_RANGE_DB = 30


def db_gain(value, span):
    value = max(0.0, min(1.0, value))
    if value <= 0:
        return 0.0
    return 10 ** ((value - 1) * span / 20)


def level(kind):
    if kind == 'video':
        return db_gain(LEVELS.get('video', 1.0), PART_RANGE_DB)
    return db_gain(LEVELS['master'], MASTER_RANGE_DB) * db_gain(LEVELS.get(kind, 1.0), PART_RANGE_DB)


def mixer():
    import pygame
    if not pygame.mixer.get_init():
        pygame.mixer.init()
    return pygame


_converted = {}


def convert_audio(file):
    if file in _converted:
        return _converted[file]
    result = None
    try:
        import hashlib
        import subprocess
        import tempfile
        from imageio_ffmpeg import get_ffmpeg_exe
        stat = os.stat(file)
        digest = hashlib.sha1(('%s|%d|%d' % (os.path.abspath(file).lower(), stat.st_size, stat.st_mtime_ns)).encode('utf-8')).hexdigest()[:20]
        folder = os.environ.get('RPGC_CACHE_DIR') or os.path.join(tempfile.gettempdir(), 'rpgc_audio')
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, digest + '.wav')
        if os.path.isfile(target) and os.path.getsize(target) > 44:
            result = target
        else:
            part = target + '.part.wav'
            flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
            run = subprocess.run([get_ffmpeg_exe(), '-y', '-nostdin', '-i', file, '-vn', '-acodec', 'pcm_s16le', '-ar', '44100', '-ac', '2', part], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, **flags)
            if run.returncode == 0 and os.path.isfile(part):
                os.replace(part, target)
                result = target
    except Exception:
        result = None
    _converted[file] = result
    return result


def load_sound(file):
    pygame = mixer()
    sound = _sounds.get(file)
    if sound is None:
        try:
            sound = pygame.mixer.Sound(file)
        except Exception:
            converted = convert_audio(file)
            if not converted:
                raise
            sound = pygame.mixer.Sound(converted)
        _sounds[file] = sound
    return sound


def play_file(file, kind='ui', gain=1.0):
    if not file or not os.path.isfile(file):
        return
    try:
        volume = level(kind) * gain
        try:
            from engine.audio import play_sfx
            if play_sfx(file, volume):
                return
        except Exception:
            pass
        sound = load_sound(file)
        sound.set_volume(max(volume, 1 / 128) if volume > 0 else 0.0)
        sound.play()
        return
    except Exception:
        pass
    try:
        if os.name == 'nt' and file.lower().endswith('.wav'):
            import winsound
            winsound.PlaySound(file, winsound.SND_FILENAME | winsound.SND_ASYNC)
    except Exception:
        pass


def music_play(file):
    try:
        pygame = mixer()
        try:
            pygame.mixer.music.load(file)
        except Exception:
            converted = convert_audio(file)
            if not converted:
                return
            pygame.mixer.music.load(converted)
        pygame.mixer.music.set_volume(level('music'))
        pygame.mixer.music.play(-1, fade_ms=600)
    except Exception:
        pass


def music_stop(fade=True):
    try:
        import pygame
        if pygame.mixer.get_init():
            if fade:
                pygame.mixer.music.fadeout(500)
            else:
                pygame.mixer.music.stop()
    except Exception:
        pass


def music_volume():
    try:
        from engine.music import jukebox
        if jukebox.enabled:
            return
    except Exception:
        pass
    try:
        import pygame
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(level('music'))
    except Exception:
        pass


def play_video_audio(file):
    if level('video') >= 0.999:
        return False
    try:
        pygame = mixer()
        sound = pygame.mixer.Sound(file)
        sound.set_volume(level('video'))
        sound.play()
        _video['sound'] = sound
        return True
    except Exception:
        return False


def stop_video_audio():
    sound = _video['sound']
    _video['sound'] = None
    if sound is not None:
        try:
            sound.stop()
        except Exception:
            pass


def clean_prefs(raw):
    prefs = dict(master=100, music=100, sfx=100, ui=100, video=100, voice=100, height=0, fps=False, fps_limit=0, keys={}, voice_language='')
    if not isinstance(raw, dict):
        return prefs
    if type(raw.get('volume')) in (int, float):
        prefs['master'] = max(0, min(100, int(raw['volume'])))
    for key in VOLUME_KEYS:
        if type(raw.get(key)) in (int, float):
            prefs[key] = max(0, min(100, int(raw[key])))
    if type(raw.get('height')) is int and 0 <= raw['height'] <= 4320:
        prefs['height'] = raw['height']
    prefs['fps'] = raw.get('fps') is True
    if type(raw.get('voice_language')) is str:
        prefs['voice_language'] = raw['voice_language']
    if raw.get('fps_limit') in FPS_CHOICES:
        prefs['fps_limit'] = raw['fps_limit']
    if isinstance(raw.get('keys'), dict):
        prefs['keys'] = raw['keys']
    return prefs


class Menu:

    def __init__(self, root, project, world, saves, quit):
        self.root = root
        self.project = project
        self.world = world
        self.saves = saves
        self.quit = quit
        self.view = MenuView(root, project)
        self.screen = None
        self.origin = 'title'
        self.slot_mode = 'load'
        self.index = 0
        self.version = 0
        self.notice = ''
        self.infos = [None] * SLOTS
        self.cache = None
        self.host = None
        self.dragging = None
        self.capturing = None
        self.slot = 0
        self.shot = None
        self.want_shot = False
        self.music_file = ''
        self.bg_start = time.monotonic()
        self.bg_cache = None
        self.thumbs = [None] * SLOTS
        self.last_card = 1
        self.page = 0
        self.trans = None
        self.point = False
        self.auto_pending = None
        self.pending_delete = None
        self.prefs = clean_prefs(saves.settings())
        self.bindings = Bindings(self.prefs['keys'])
        self.apply_levels()

    @property
    def active(self):
        return self.screen is not None

    @property
    def cfg(self):
        return ensure(self.project)

    def apply_levels(self):
        for key in VOLUME_KEYS:
            LEVELS[key] = self.prefs[key] / 100
        music_volume()
        world = getattr(self, 'world', None)
        if world is not None:
            world.voice_language = self.prefs.get('voice_language') or ''
            voice = getattr(world, 'voice', None)
            if voice is not None:
                gain = LEVELS['voice']
                try:
                    from engine import audio
                    if isinstance(voice, audio.Voice):
                        mixer = audio.engine()
                        if mixer is not None:
                            with mixer.lock:
                                voice.gain = gain
                    elif hasattr(voice, 'set_volume'):
                        voice.set_volume(gain)
                except Exception:
                    pass

    def sync_music(self):
        try:
            from engine.music import jukebox
        except Exception:
            return
        if self.screen is None:
            want = None
        elif self.trans is not None:
            want = ''
        else:
            file = self.cfg.get('music' if self.origin == 'title' else 'music_pause', '')
            if file and os.path.isfile(file):
                want = file
            else:
                want = '' if self.origin == 'title' else None
        jukebox.set_menu(want)

    def shutdown(self):
        self.music_file = ''
        try:
            from engine.music import jukebox
            jukebox.shutdown()
        except Exception:
            music_stop(False)

    def store(self):
        self.prefs['keys'] = {action: list(keys) for action, keys in self.bindings.data.items()}
        self.saves.save_settings(self.prefs)

    def translate(self, raw):
        return self.bindings.translate(raw)

    def preload(self):
        for kind in ('hover', 'click', 'back'):
            file = self.cfg['sounds'].get(kind, '')
            if file and os.path.isfile(file) and file not in _sounds:
                try:
                    load_sound(file)
                except Exception:
                    pass

    def start(self):
        import logging
        log = logging.getLogger('rpg')
        started = time.perf_counter()
        self.preload()
        log.info('Старт: звуки меню загружены за %.2f с', time.perf_counter() - started)
        started = time.perf_counter()
        try:
            self.view.is_animated()
        except Exception:
            pass
        log.info('Старт: фон меню подготовлен за %.2f с', time.perf_counter() - started)
        host = self.host
        try:
            if host is not None and self.prefs['height'] > 0:
                for size in host.resolution_options():
                    if size[1] == self.prefs['height']:
                        host.set_resolution(*size)
                        break
            if host is not None and self.prefs['fps_limit'] and hasattr(host, 'set_fps_limit'):
                host.set_fps_limit(self.prefs['fps_limit'])
            if host is not None and self.prefs['fps'] and hasattr(host, 'toggle_hud') and not host.hud_on:
                host.toggle_hud()
        except Exception:
            pass

    def animated(self):
        try:
            return self.opaque() and self.view.is_animated()
        except Exception:
            return False

    def background_frame(self):
        return self.view.frame_at(time.monotonic() - self.bg_start)

    def background_image(self, size):
        index, picture = self.background_frame()
        key = (index, tuple(size))
        if self.bg_cache is None or self.bg_cache[0] != key:
            self.bg_cache = (key, self.view.compose_bg(picture, size))
        return self.bg_cache[1]

    def opaque(self):
        return self.screen == 'title' or (self.screen in ('slots',) + SETTINGS_SCREENS and self.origin == 'title')

    def has_cursor(self):
        file = self.cfg['cursor'].get('file')
        return bool(file) and os.path.isfile(file)

    def cursor_sprite(self, size):
        return self.view.cursor(size) if self.has_cursor() else None

    def changed(self):
        self.version += 1
        self.cache = None
        self.sync_music()

    def refresh(self):
        self.infos = self.saves.infos()
        self.thumbs = [str(self.saves.thumb_path(n)) if self.infos[n - 1] and self.saves.thumb_path(n).is_file() else None for n in range(1, SLOTS + 1)]

    def save_point(self, request):
        if request.get('mode') == 'auto':
            self.auto_pending = max(1, min(SLOTS, int(request.get('slot', 1))))
            return
        self.open('pause')
        self.point = True
        self.go_slots('save')

    def auto_save(self):
        slot = self.auto_pending
        self.auto_pending = None
        if slot is None:
            return
        try:
            self.saves.write(slot, self.world.save_state(), self.world.map_id, self.shot)
            play_file(self.cfg['sounds'].get('save', ''), 'ui')
        except Exception:
            pass

    def set_shot(self, image):
        self.want_shot = False
        if image is None:
            self.shot = None
            return
        try:
            image = image.convert('RGB')
            image.thumbnail((480, 300))
            self.shot = image
        except Exception:
            self.shot = None

    def track(self):
        if self.screen == 'slots':
            items = self.items()
            if 0 <= self.index < len(items) and items[self.index].get('kind') == 'card':
                self.last_card = items[self.index]['number']

    def can_save(self):
        try:
            return self.world.is_idle()
        except Exception:
            return False

    def resolutions(self):
        try:
            return list(self.host.resolution_options()) if self.host is not None else []
        except Exception:
            return []

    def context(self):
        host = self.host
        options = self.resolutions()
        res = None
        if options:
            height = self.prefs['height']
            match = next((s for s in options if s[1] == height), None)
            default = host.default_resolution()
            res = '%dx%d' % match if match else 'Авто (%dx%d)' % tuple(default)
        return dict(voice_language=self.prefs.get('voice_language') or '', volumes={key: self.prefs[key] for key in VOLUME_KEYS}, res=res, full=bool(getattr(host, 'fullscreen', False)), fps=bool(getattr(host, 'hud_on', False)) if hasattr(host, 'toggle_hud') else None, limit=fps_text(self.prefs['fps_limit']) if hasattr(host, 'set_fps_limit') else None, keys=self.bindings.labels(), slot=self.slot, capture=self.capturing)

    def items(self):
        if self.screen in ('title', 'pause'):
            items = self.view.items(self.screen)
            if self.screen == 'pause' and not self.cfg.get('allow_save', True):
                items = [i for i in items if i['id'] != 'save']
            have = any(self.infos)
            for item in items:
                if item['id'] in ('continue', 'load'):
                    item['enabled'] = have
                elif item['id'] == 'save':
                    item['enabled'] = self.can_save()
            if self.screen == 'pause' and not self.project.get('items'):
                items = [i for i in items if i['id'] != 'items']
            return items
        if self.screen == 'items':
            return self.items_list()
        if self.screen in SETTINGS_SCREENS:
            return self.view.items(self.screen, self.context())
        start = self.page * PER_PAGE
        labels = []
        for number in range(start + 1, min(start + PER_PAGE, SLOTS) + 1):
            info = self.infos[number - 1]
            if info:
                when = time.strftime('%d.%m.%Y %H:%M', time.localtime(info.get('time', 0)))
                labels.append(dict(number=number, title='%d. %s' % (number, info.get('where') or 'Сохранение'), sub=when, thumb=self.thumbs[number - 1], enabled=True, empty=False))
            else:
                labels.append(dict(number=number, title='%d. Пусто' % number, sub='', thumb=None, enabled=self.slot_mode == 'save', empty=True))
        items = self.view.items('slots', labels)
        for item in items:
            if item['id'] == 'delete':
                item['enabled'] = bool(self.infos[self.last_card - 1])
            elif item['id'] == 'slot_action':
                item['text'] = 'Загрузить' if self.slot_mode == 'load' else 'Сохранить'
                item['enabled'] = bool(self.infos[self.last_card - 1]) if self.slot_mode == 'load' else True
            elif item['id'] == 'prev':
                item['enabled'] = self.page > 0
            elif item['id'] == 'next':
                item['enabled'] = self.page < PAGES - 1
            elif item.get('kind') == 'card':
                item['chosen'] = item['number'] == self.last_card
        return items

    def item_rows(self):
        flags = self.world.flags
        result = []
        for key, item in (self.project.get('items') or {}).items():
            count = int(flags.get('item:' + key, 0))
            if count > 0:
                result.append((key, item, count))
        return result

    def items_list(self):
        rows = self.item_rows()
        keys = [key for key, _, _ in rows]
        shown = 7
        chosen = getattr(self, 'inv_sel', None)
        if chosen not in keys:
            chosen = keys[0] if keys else None
        if chosen != getattr(self, 'inv_desc_for', None):
            self.inv_desc_for = chosen
            self.inv_desc = 0
        self.inv_sel = chosen
        top = max(0, min(getattr(self, 'inv_scroll', 0), max(0, len(rows) - shown)))
        self.inv_scroll = top
        chunk = rows[top:top + shown]
        data = dict(rows=[dict(id=key, name=self.world.tr(item.get('name', key)), count=count, icon=item.get('icon', ''), kind=item.get('kind', 'item'), chosen=key == chosen) for key, item, count in chunk], top=top, total=len(rows), shown=shown)
        if chosen:
            item = self.project['items'][chosen]
            hint = 'Можно использовать' if item.get('on_use') else 'Использовать нельзя'
            data['desc'] = dict(name=self.world.tr(item.get('name', chosen)), text=self.world.tr(item.get('description', '')), icon=item.get('icon', ''), scroll=getattr(self, 'inv_desc', 0), extra='В наличии: %d. %s.' % (int(self.world.flags.get('item:' + chosen, 0)), hint))
        return self.view.items('items', data)

    def inventory_shortcut(self):
        if self.trans is not None or not self.project.get('items'):
            return
        if self.screen == 'items':
            if getattr(self, 'inv_direct', False):
                self.close()
            else:
                self.leave_items()
        elif self.screen is None and self.world.is_idle() and not self.world.images and not self.world.save_request:
            self.open('pause')
            self.open_items()
            self.inv_direct = True
        elif self.screen == 'pause' and self.world.is_idle():
            self.open_items()

    def open_items(self):
        self.inv_direct = False
        self.inv_page = 0
        self.inv_scroll = 0
        self.inv_sel = None
        self.screen = 'items'
        self.notice = ''
        self.capturing = None
        self.sound('click')
        self.index = self.first_enabled()
        self.changed()

    def leave_items(self):
        self.sound('back')
        if getattr(self, 'inv_direct', False):
            self.close()
            return
        self.screen = 'pause'
        self.notice = ''
        self.index = self.first_enabled()
        self.changed()

    def items_move(self, delta):
        keys = [key for key, _, _ in self.item_rows()]
        if not keys:
            return
        chosen = getattr(self, 'inv_sel', None)
        at = keys.index(chosen) if chosen in keys else 0
        at = max(0, min(len(keys) - 1, at + delta))
        top = getattr(self, 'inv_scroll', 0)
        if at < top:
            top = at
        elif at >= top + 7:
            top = at - 6
        self.inv_scroll = top
        self.inv_sel = keys[at]
        self.index = at - top
        self.sound('hover')
        self.changed()

    def items_turn(self, delta):
        self.items_move(delta * 7)

    def wheel(self, dy, pos=None, size=None):
        if self.screen != 'items' or self.trans is not None:
            return
        if pos is not None and size is not None:
            items = self.items()
            at = self.view.hit(items, pos, size)
            if at is not None and items[at]['id'] == 'desc':
                limit = int(getattr(self.view, 'desc_max', 0))
                value = max(0, min(limit, getattr(self, 'inv_desc', 0) - int(dy)))
                if value != getattr(self, 'inv_desc', 0):
                    self.inv_desc = value
                    self.sound('hover')
                    self.changed()
                return
        total = len(self.item_rows())
        old = getattr(self, 'inv_scroll', 0)
        top = max(0, min(max(0, total - 7), old - int(dy)))
        if top != old:
            self.inv_scroll = top
            self.sound('hover')
            self.changed()

    def items_key(self, name):
        if name in ('Up', 'w'):
            self.items_move(-1)
            return True
        if name in ('Down', 's'):
            self.items_move(1)
            return True
        if name in ('page up', 'Prior'):
            self.items_move(-7)
            return True
        if name in ('page down', 'Next'):
            self.items_move(7)
            return True
        return name in ('Left', 'a', 'Right', 'd')

    def use_selected(self):
        key = getattr(self, 'inv_sel', None)
        item = (self.project.get('items') or {}).get(key)
        if item is None:
            return
        if not item.get('on_use'):
            self.notice = 'Этот предмет нельзя использовать'
            self.changed()
            return
        self.sound('click')
        self.close()
        self.world.use_item(key)

    def items_press(self):
        items = self.items()
        if not 0 <= self.index < len(items):
            return
        item = items[self.index]
        ident = item['id']
        if ident == 'back':
            self.leave_items()
        elif ident == 'prev':
            self.items_turn(-1)
        elif ident == 'next':
            self.items_turn(1)
        elif item.get('kind') == 'stack':
            self.inv_sel = item['key_id']
            self.use_selected()
        elif ident == 'use':
            self.use_selected()

    def items_click(self, item):
        if item.get('kind') == 'stack':
            key = item['key_id']
            now = time.monotonic()
            again = getattr(self, 'inv_last', None) == key and now - getattr(self, 'inv_time', 0.0) < 0.5
            self.inv_sel = key
            self.inv_last = key
            self.inv_time = now
            if again:
                self.use_selected()
                return
            self.sound('click')
            self.changed()
        else:
            self.items_press()

    def press(self):
        if self.screen == 'items':
            self.items_press()
            return
        items = self.items()
        if self.screen == 'pause' and 0 <= self.index < len(items) and items[self.index]['id'] == 'items':
            self.open_items()
            return
        self.activate()

    def leave(self):
        if self.screen == 'items':
            self.leave_items()
        else:
            self.back()

    def first_enabled(self):
        for i, item in enumerate(self.items()):
            if item.get('enabled', True):
                return i
        return 0

    def open(self, screen):
        self.origin = screen
        self.screen = screen
        self.notice = ''
        self.capturing = None
        self.dragging = None
        self.pending_delete = None
        self.point = False
        if screen == 'pause':
            self.want_shot = True
        else:
            self.bg_start = time.monotonic()
        self.refresh()
        self.index = self.first_enabled()
        self.changed()

    def close(self):
        self.point = False
        self.screen = None
        self.notice = ''
        self.capturing = None
        self.dragging = None
        self.changed()

    def sound(self, kind):
        play_file(self.cfg['sounds'].get(kind, ''), 'ui')

    def move(self, delta):
        items = self.items()
        if not items:
            return
        index = self.index
        for _ in range(len(items)):
            index = (index + delta) % len(items)
            if items[index].get('enabled', True):
                if index != self.index:
                    self.index = index
                    self.notice = ''
                    self.sound('hover')
                    self.track()
                    self.changed()
                return

    def begin(self, action):
        fx = self.cfg.get('transition', {})
        effect = fx.get('effect', 'fade')
        duration = float(fx.get('duration', 1.0))
        if effect == 'none' or duration < 0.05:
            try:
                action()
            except Exception as exc:
                self.notice = 'Не удалось загрузить: ' + str(exc)[:60]
                self.changed()
                return
            self.close()
            return
        self.trans = dict(start=time.monotonic(), dur=duration, effect=effect, color=fx.get('color', '#000000'), action=action, done=False)
        # музыка: управляется engine/music.py
        self.changed()

    def advance(self):
        t = self.trans
        if t is None:
            return None
        p = (time.monotonic() - t['start']) / t['dur']
        if p >= 0.5 and not t['done']:
            t['done'] = True
            try:
                t['action']()
                self.close()
            except Exception as exc:
                self.notice = 'Не удалось загрузить: ' + str(exc)[:60]
                self.changed()
        if p >= 1.0:
            self.trans = None
            return None
        alpha = p * 2 if p < 0.5 else (1 - p) * 2
        return dict(effect=t['effect'], alpha=max(0.0, min(1.0, alpha)), color=t['color'])

    def apply_fx(self, frame, fx):
        frame = frame.convert('RGB')
        alpha = fx['alpha']
        if fx['effect'] == 'noise':
            if not hasattr(self, 'noises'):
                self.noises = [Image.effect_noise((192, 108), 90).convert('RGB') for _ in range(6)]
            noise = self.noises[int(time.monotonic() * 24) % 6].resize(frame.size, Image.Resampling.NEAREST)
            frame = Image.blend(frame, Image.new('RGB', frame.size, (0, 0, 0)), alpha * 0.5)
            return Image.blend(frame, noise, min(1.0, alpha * 0.9))
        color = (255, 255, 255) if fx['effect'] == 'flash' else rgb(fx['color'])
        return Image.blend(frame, Image.new('RGB', frame.size, color), alpha)

    def hover(self, pos, size):
        if self.trans is not None:
            return
        items = self.items()
        index = self.view.hit(items, pos, size)
        if index is not None and self.screen == 'slots' and items[index].get('kind') == 'card':
            return
        if index is not None and index != self.index and items[index].get('enabled', True):
            self.index = index
            self.notice = ''
            self.sound('hover')
            self.track()
            self.changed()

    def slider_to(self, item, rect, x):
        parts = self.view.parts(item, rect)
        left, _, right, _ = parts['track']
        value = round(max(0.0, min(1.0, (x - left) / max(1, right - left))) * 100)
        self.set_volume(item['id'][4:], value)

    def set_volume(self, key, value, quiet=False):
        value = max(0, min(100, int(value)))
        if self.prefs[key] == value:
            return
        self.prefs[key] = value
        self.apply_levels()
        try:
            from engine.music import log
            log('ползунок %s = %d (LEVELS: %s)' % (key, value, dict(LEVELS)))
        except Exception:
            pass
        self.store()
        self.changed()
        if not quiet:
            self.sound('click')

    def click(self, pos, size):
        if self.trans is not None:
            return
        items = self.items()
        self.capturing = None
        index = self.view.hit(items, pos, size)
        if index is None or not items[index].get('enabled', True):
            return
        self.index = index
        self.track()
        item = items[index]
        kind = item.get('kind', 'button')
        if self.screen == 'items':
            self.items_click(item)
            return
        if kind == 'card':
            self.changed()
            return
        if kind == 'button':
            if self.screen == 'pause' and item['id'] == 'items':
                self.open_items()
                return
            self.activate()
            return
        rect = self.view.rects(items, size)[index]
        part = self.view.part_at(item, rect, pos)
        if kind == 'slider':
            if part == 'minus':
                self.adjust(-1)
            elif part == 'plus':
                self.adjust(1)
            elif part == 'track':
                self.dragging = (index, size)
                self.slider_to(item, rect, pos[0])
        elif kind == 'choice':
            self.adjust(-1 if part == 'minus' else 1)
        elif kind == 'keys':
            if part in ('k1', 'k2'):
                self.slot = 0 if part == 'k1' else 1
                self.capturing = (item['id'][4:], self.slot)
            self.changed()

    def drag(self, pos, size):
        if self.dragging is None:
            return False
        items = self.items()
        index = self.dragging[0]
        if index < len(items) and items[index].get('kind') == 'slider':
            self.slider_to(items[index], self.view.rects(items, size)[index], pos[0])
        return True

    def release(self):
        self.dragging = None

    def key(self, name):
        if self.trans is not None:
            return
        if self.capturing is not None:
            if name == 'Escape':
                self.capturing = None
                self.changed()
            return
        if self.screen == 'items' and self.items_key(name):
            return
        if self.screen == 'slots' and name in ('Up', 'w', 'Down', 's', 'Left', 'a', 'Right', 'd'):
            self.step(name)
        elif self.screen == 'slots' and name == 'Delete':
            self.request_delete(self.last_card)
        elif self.screen == 'slots' and name in ('page up', 'Prior'):
            self.set_page(self.page - 1)
        elif self.screen == 'slots' and name in ('page down', 'Next'):
            self.set_page(self.page + 1)
        elif name in ('Up', 'w'):
            self.move(-1)
        elif name in ('Down', 's'):
            self.move(1)
        elif name in ('Left', 'a', 'Right', 'd'):
            self.adjust(-1 if name in ('Left', 'a') else 1, arrows=True)
        elif name in ('space', 'Return'):
            self.press()
        elif name == 'Escape':
            self.leave()

    def step(self, name):
        dx, dy = {'Up': (0, -1), 'w': (0, -1), 'Down': (0, 1), 's': (0, 1), 'Left': (-1, 0), 'a': (-1, 0), 'Right': (1, 0), 'd': (1, 0)}[name]
        items = self.items()
        cur = items[self.index]
        if self.screen == 'slots' and dx and cur.get('kind') == 'card':
            local = (cur['number'] - 1) % PER_PAGE
            if (dx > 0 and local % 3 == 2 or dx < 0 and local % 3 == 0) and 0 <= self.page + dx < PAGES:
                self.set_page(self.page + dx, (local // 3) * 3 + (0 if dx > 0 else 2))
                return
        best = None
        for i, item in enumerate(items):
            if i == self.index or not item.get('enabled', True):
                continue
            vx = item['x'] - cur['x']
            vy = item['y'] - cur['y']
            along = vx * dx + vy * dy
            cross = abs(vx) if dy else abs(vy)
            if along > 0.01:
                score = along + 2 * cross
                if best is None or score < best[0]:
                    best = (score, i)
        if best is None:
            for i, item in enumerate(items):
                if i == self.index or not item.get('enabled', True):
                    continue
                vx = item['x'] - cur['x']
                vy = item['y'] - cur['y']
                along = vx * dx + vy * dy
                cross = abs(vx) if dy else abs(vy)
                score = cross * 2 - along
                if along < -0.01 and (best is None or score < best[0]):
                    best = (score, i)
        if best is None and dx and self.screen == 'slots':
            row = items[self.index].get('number')
            if row and 0 <= self.page + dx < PAGES:
                local = (row - 1) % PER_PAGE
                col = 2 if dx < 0 else 0
                self.set_page(self.page + dx, (local // 3) * 3 + col)
            return
        if best is not None:
            self.index = best[1]
            self.notice = ''
            self.sound('hover')
            self.track()
            self.changed()

    def set_page(self, page, local=None):
        page = max(0, min(PAGES - 1, page))
        if page == self.page and local is None:
            return
        self.page = page
        self.sound('hover')
        items = self.items()
        pick = None
        if local is not None and local < PER_PAGE and local < sum(1 for i in items if i.get('kind') == 'card') and items[local].get('enabled', True):
            pick = local
        if pick is None:
            pick = next((i for i, item in enumerate(items) if item.get('kind') == 'card' and item.get('enabled', True)), self.first_enabled())
        self.index = pick
        self.track()
        self.changed()

    def request_delete(self, number):
        if not self.infos[number - 1]:
            self.notice = 'Слот пуст'
        else:
            self.saves.delete(number)
            self.refresh()
            self.notice = 'Сохранение %d удалено' % number
            items = self.items()
            if not items[self.index].get('enabled', True):
                self.index = self.first_enabled()
        self.changed()

    def capture(self, raw):
        if self.capturing is None:
            return
        if raw == 'Escape':
            self.capturing = None
        elif raw in RESERVED:
            self.notice = 'Эта клавиша занята системой'
        else:
            action, slot = self.capturing
            self.bindings.assign(action, slot, raw)
            self.store()
            self.capturing = None
            self.notice = ''
        self.changed()

    def adjust(self, direction, wrap=False, arrows=False):
        items = self.items()
        if not items:
            return
        item = items[self.index]
        kind = item.get('kind', 'button')
        key = item['id']
        if kind == 'slider':
            self.set_volume(key[4:], self.prefs[key[4:]] + direction)
        elif kind == 'keys':
            if arrows:
                self.slot = 0 if direction < 0 else 1
                self.changed()
        elif kind == 'choice':
            self.change_choice(key, direction)

    def change_choice(self, key, direction):
        host = self.host
        if key == 'fullscreen' and host is not None:
            host.toggle_fullscreen()
        elif key == 'fps' and host is not None and hasattr(host, 'toggle_hud'):
            host.toggle_hud()
            self.prefs['fps'] = bool(host.hud_on)
            self.store()
        elif key == 'fpslimit' and host is not None and hasattr(host, 'set_fps_limit'):
            current = FPS_CHOICES.index(self.prefs['fps_limit'])
            self.prefs['fps_limit'] = FPS_CHOICES[(current + direction) % len(FPS_CHOICES)]
            host.set_fps_limit(self.prefs['fps_limit'])
            self.store()
        elif key == 'res' and host is not None:
            options = [0] + [s[1] for s in self.resolutions()]
            current = options.index(self.prefs['height']) if self.prefs['height'] in options else 0
            height = options[(current + direction) % len(options)]
            self.prefs['height'] = height
            size = host.default_resolution() if height == 0 else next(s for s in self.resolutions() if s[1] == height)
            host.set_resolution(*size)
            self.store()
        elif key == 'voice_language':
            self.cycle_voice_language(direction)
        elif key == 'language':
            self.cycle_language(direction)
        self.sound('click')
        self.changed()

    def cycle_language(self, direction):
        from engine import language
        codes = [code for code, name in language.choices(self.project)]
        now = getattr(self, 'language_code', None) or language.read()
        index = codes.index(now) if now in codes else 0
        self.language_code = codes[(index + direction) % len(codes)]
        language.write(self.language_code)
        language.apply(self.world, self.project, self.language_code)
        self.view.language_title = language.title(self.language_code)

    def cycle_voice_language(self, direction):
        from engine import language
        codes = [''] + [code for code, name in language.choices(self.project)]
        now = self.prefs.get('voice_language') or ''
        index = codes.index(now) if now in codes else 0
        self.prefs['voice_language'] = codes[(index + direction) % len(codes)]
        world = getattr(self, 'world', None)
        if world is not None:
            world.voice_language = self.prefs['voice_language']
        self.store()
        self.view.language_title = None

    def back(self):
        if self.screen in ('audio', 'video', 'keys'):
            self.sound('back')
            self.screen = 'settings'
            self.index = 0
            self.capturing = None
            self.changed()
        elif self.screen in ('slots', 'settings'):
            self.sound('back')
            if self.point:
                self.close()
            else:
                self.open(self.origin)
        elif self.screen == 'pause':
            self.sound('back')
            self.close()

    def go(self, screen):
        self.screen = screen
        self.notice = ''
        self.capturing = None
        self.index = 0
        self.changed()

    def go_slots(self, mode):
        self.slot_mode = mode
        self.screen = 'slots'
        self.notice = ''
        self.page = max(0, min(PAGES - 1, (self.last_card - 1) // PER_PAGE))
        self.refresh()
        self.index = self.first_enabled()
        self.track()
        self.changed()

    def load_slot(self, number):
        data = self.saves.read(number)
        if not data:
            self.notice = 'Слот пуст'
            self.changed()
            return
        play_file(self.cfg['sounds'].get('load', ''), 'ui')
        self.begin(lambda: self.world.load_state(data['state']))

    def slot_do(self, number):
        self.sound('click')
        if self.slot_mode == 'load':
            self.load_slot(number)
            return
        try:
            self.saves.write(number, self.world.save_state(), self.world.map_id, self.shot)
            self.refresh()
            self.notice = 'Сохранено в слот %d' % number
            play_file(self.cfg['sounds'].get('save', ''), 'ui')
            if self.point:
                self.close()
                return
        except Exception as exc:
            self.notice = 'Не удалось сохранить: ' + str(exc)[:60]
        self.changed()

    def activate(self):
        if self.trans is not None:
            return
        items = self.items()
        if not items or not items[self.index].get('enabled', True):
            return
        item = items[self.index]
        key = item['id']
        kind = item.get('kind', 'button')
        if key == 'back':
            self.back()
            return
        if key == 'delete':
            self.request_delete(self.last_card)
            return
        if key in ('prev', 'next'):
            self.set_page(self.page + (1 if key == 'next' else -1))
            if self.items()[self.index].get('kind') != 'card':
                self.index = self.first_enabled()
            self.changed()
            return
        if key == 'slot_action':
            self.slot_do(self.last_card)
            return
        if kind == 'card':
            self.slot_do(item['number'])
            return
        if kind == 'choice':
            self.change_choice(key, 1)
            return
        if kind == 'keys':
            self.capturing = (key[4:], self.slot)
            self.changed()
            return
        if kind == 'slider':
            return
        self.sound('click')
        if key == 'new':
            self.begin(self.world.new_game)
        elif key == 'continue':
            latest = self.saves.latest()
            if latest:
                self.load_slot(latest)
        elif key == 'load':
            self.go_slots('load')
        elif key == 'save':
            self.go_slots('save')
        elif key == 'settings':
            self.go('settings')
        elif key in ('audio', 'video', 'keys'):
            self.go(key)
        elif key == 'keys_reset':
            self.bindings.reset()
            self.store()
            self.changed()
        elif key == 'resume':
            self.close()
        elif key == 'title':
            self.open('title')
        elif key == 'exit':
            self.quit()
    def render(self, size):
        flat = self.animated()
        key = (self.version, tuple(size), flat)
        if self.cache is None or self.cache[0] != key:
            items = self.items()
            heading = self.view.heading(self.screen, self.slot_mode)
            if self.screen == 'slots' and heading:
                heading['text'] += '  (стр. %d/%d)' % (self.page + 1, PAGES)
            labels = self.view.visible_labels(self.screen)
            self.cache = (key, self.view.render(items, self.index, size, self.opaque(), heading, self.notice, not flat, labels))
        return self.cache[1]
