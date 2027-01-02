import copy
import math
import os
import re
import subprocess
import tempfile
import time
from engine.player import Player
from engine.npcs import NPCs
from engine.transition import Transition
from engine.text import pages
from engine.zones import object_zones
from engine.areas import is_area, covers, rect, offset, has_grow, contains_point
from engine.passage import reach_blocked
from engine.portraits import resolve as resolve_portrait
from project.schema import active_page, condition_ok

AREA_REACH = 1.15
OBJECT_REACH = 1.65
VAR_LIMIT = 999999
VAR_TEXT = re.compile(r'\{((?:var|item)_\d+)\}')
AND_TARGETS = ('sound', 'show_image', 'show_video', 'hide_image', 'text', 'choice', 'hide_hero', 'show_hero', 'fade_out', 'fade_in')
MEDIA_KINDS = ('show_image', 'show_video')
PARALLEL_INSTANT = ('switch', 'self_switch', 'variable', 'give_item', 'take_item', 'comment', 'separator')
AUTO_FADE_IN = 0.5

class World:

    def __init__(self, root, project):
        self.root = root
        self.project = project
        self.language = None
        self.map_id = project['start_map']
        self.player = Player(self.map['spawn'])
        self.flags = {}
        for key in project.get('variables', {}):
            self.flags['var:' + key] = 0
        for key in project.get('items', {}):
            self.flags['item:' + key] = 0
        self.self_flags = {}
        self.dialogue = []
        self.page_started = 0.0
        self.choice = None
        self.pending = []
        self.event_key = ''
        self.touch_lock = None
        self.touching = set()
        self.images = []
        self.dialogue_images = []
        self.portraits = []
        self.speaker = None
        self.pending_hide = False
        self.hero_hidden = False
        self.hero_alpha = 1.0
        self.hero_fade = None
        self.last_kind = ''
        self.video_callback = None
        self.video_audio = None
        self.voice = None
        self.interact_cooldown = 0.0
        self.event_cooldown = {}
        self.wait_until = 0.0
        self.save_request = None
        self.scene_view = None
        self.npcs = NPCs(self)
        self.transition = Transition()
        self._announce_music(True)

    @property
    def map(self):
        return self.project['maps'][self.map_id]

    def origin(self, e):
        t = self.map['tile_size']
        x, y = self.npcs.position(e)
        return (int(x // t), int(y // t))

    def touch_cover(self, cx, cy, px=None, py=None):
        keys = set()
        t = self.map['tile_size']
        for e in self.map['events']:
            pg = active_page(e, self.flags, self.self_flags, self.map_id + ':' + e['id'])
            if not pg or pg['trigger'] != 'touch':
                continue
            if px is not None and has_grow(e):
                hit = contains_point(e, *self.origin(e), t, px, py)
            else:
                hit = covers(e, *self.origin(e), cx, cy)
            if hit:
                keys.add(e['id'])
        return keys

    def collision_map(self):
        m = dict(self.map)
        t = m['tile_size']
        zones = list(object_zones(self.project, self.map))
        for e in m['events']:
            if is_area(e):
                pg = active_page(e, self.flags, self.self_flags, self.map_id + ':' + e['id'])
                if pg and pg.get('solid', False):
                    zones.append(rect(e, *self.origin(e), t))
        m['_zones'] = zones
        return m

    def typed_chars(self):
        if not self.dialogue:
            return None
        speed = self.dialogue[0].get('style', {}).get('speed', 0)
        if speed <= 0:
            return None
        total = sum((len(line) for line in self.dialogue[0]['lines']))
        count = int((time.monotonic() - self.page_started) * speed)
        return None if count >= total else max(0, count)

    def tr(self, text):
        language = self.language or getattr(type(self), 'default_language', None)
        if not language:
            return text
        from project.translations import translate
        return translate(self.project, language, text)

    def fill_vars(self, text):
        def value(match):
            key = ('var:' if match.group(1).startswith('var_') else 'item:') + match.group(1)
            return str(self.flags[key]) if key in self.flags else match.group(0)
        return VAR_TEXT.sub(value, text)

    def choice_view(self):
        if self.choice is None or len(self.dialogue) != 1 or self.typed_chars() is not None:
            return None
        return dict(labels=list(self.choice['labels']), index=self.choice['index'])

    def choice_cancelable(self):
        return self.choice is not None and len(self.dialogue) == 1 and (self.typed_chars() is None) and (self.choice['cancel'] is not None)

    def choice_step(self, delta):
        if self.choice is not None and len(self.dialogue) == 1 and (self.typed_chars() is None):
            self.choice['index'] = (self.choice['index'] + delta) % len(self.choice['labels'])

    def cancel_choice(self):
        if self.choice_cancelable():
            self.finish_choice(self.choice['cancel'])

    def begin_choice(self, c):
        options = c['options']
        self.dialogue = pages(self.root, self.project, self.fill_vars(self.tr(c.get('name', ''))), self.fill_vars(self.tr(c.get('text', ''))), c.get('style'), c.get('face'))
        self.page_started = time.monotonic()
        cancel = c.get('cancel')
        self.choice = dict(labels=[self.tr(o['label']) for o in options], branches=[copy.deepcopy(o['commands']) for o in options], cancel=copy.deepcopy(cancel) if cancel is not None else None, index=0)

    def finish_choice(self, branch):
        self.choice = None
        self.dialogue = []
        self.interact_cooldown = time.monotonic() + 0.35
        self.pending = list(branch) + self.pending
        self.advance()

    def is_idle(self):
        return not (self.pending or self.dialogue or self.scene_view is not None or self.choice is not None or self.transition.active or self.transition.holding or self.hero_fade or time.monotonic() < self.wait_until)

    def new_game(self):
        callback = self.video_callback
        self.__init__(self.root, self.project)
        self.video_callback = callback

    def save_state(self):
        p = self.player
        return dict(map_id=self.map_id, x=p.x, y=p.y, direction=p.direction, pose=p.pose, flags=dict(self.flags), self_flags=dict(self.self_flags), hero_hidden=bool(self.hero_hidden), hero_alpha=float(self.hero_alpha))

    def load_state(self, state):
        if state.get('map_id') not in self.project['maps']:
            raise ValueError('карта не найдена')
        callback = self.video_callback
        self.__init__(self.root, self.project)
        self.video_callback = callback
        self.map_id = state['map_id']
        player = Player([float(state['x']), float(state['y'])])
        player.direction = int(state.get('direction', 0)) % 4
        pose = state.get('pose')
        player.pose = pose if pose in (4, 5, 6, 7) else None
        self.player = player
        for key, value in state.get('flags', {}).items():
            if type(value) in (bool, int):
                self.flags[key] = value
        self.self_flags = {k: v for k, v in state.get('self_flags', {}).items() if type(v) is bool}
        self.hero_hidden = bool(state.get('hero_hidden', False))
        self.hero_alpha = float(state.get('hero_alpha', 0.0 if self.hero_hidden else 1.0))
        t = self.map['tile_size']
        self.touch_lock = (self.map_id, int(player.x // t), int(player.y // t))
        self.touching = self.touch_cover(self.touch_lock[1], self.touch_lock[2])
        self._announce_music(True)

    def snapshot(self, t):
        return dict(t=t, map_id=self.map_id, player=self.player.state(), hero_hidden=self.hero_hidden, hero_alpha=self.hero_alpha, flags=copy.deepcopy(self.flags), self_flags=copy.deepcopy(self.self_flags), dialogue=copy.deepcopy(self.dialogue), choice=self.choice_view(), typed=self.typed_chars(), actors=self.npcs.snapshot(), fade=self.transition.alpha, flash=self.transition.flash_alpha, images=copy.deepcopy(self.images), portraits=copy.deepcopy(self.portrait_state()))

    def set_cast(self, members):
        result = []
        for m in members:
            src = resolve_portrait(self.project, dict(id=m.get('char'), pose=m.get('pose')), m.get('preset'))
            if src is not None:
                result.append(dict(char=m['char'], src=src))
        self.portraits = result

    def portrait_state(self):
        return dict(items=self.portraits, speaker=self.speaker)

    def view_state(self):
        return dict(map_id=self.map_id, player=self.player.state(), hero_hidden=self.hero_hidden, hero_alpha=self.hero_alpha, flags=self.flags, self_flags=self.self_flags, dialogue=self.dialogue, choice=self.choice_view(), typed=self.typed_chars(), actors=self.npcs.snapshot(), fade=self.transition.alpha, flash=self.transition.flash_alpha, images=self.images, portraits=self.portrait_state())

    def _announce_music(self, reset=False):
        try:
            from engine.music import jukebox, place_music
            jukebox.set_fades(self.project.get('music_fade_out'), self.project.get('music_fade_in'))
            jukebox.set_place(place_music(self), reset=reset)
        except Exception as exc:
            print('Music error:', exc)

    def _transfer(self, c):
        self.map_id = c['target']
        t = self.map['tile_size']
        self.player = Player([(c['tx'] + 0.5) * t, (c['ty'] + 0.85) * t])
        self.player.direction = c.get('direction', 0)
        self.touch_lock = (self.map_id, int(self.player.x // t), int(self.player.y // t))
        self.touching = self.touch_cover(self.touch_lock[1], self.touch_lock[2])
        self._announce_music()

    def start(self, event):
        if self.transition.active:
            return
        key = self.map_id + ':' + event['id']
        if time.monotonic() < self.event_cooldown.get(key, 0.0):
            return
        self.event_key = key
        self.last_kind = ''
        pg = active_page(event, self.flags, self.self_flags, self.event_key)
        if pg:
            self.npcs.face(event)
            self.pending = copy.deepcopy(pg['commands'])
            self.advance()

    def _replace_event_images(self):
        kept = [i for i, image in enumerate(self.images) if image.get('event') != self.event_key]
        remap = {old: new for new, old in enumerate(kept)}
        self.images = [self.images[i] for i in kept]
        self.dialogue_images = [remap[i] for i in self.dialogue_images if i in remap]

    def _hide_last_image(self):
        if not self.images:
            return
        index = len(self.images) - 1
        item = self.images.pop()
        self.dialogue_images = [i for i in self.dialogue_images if i != index]
        if item.get('type') == 'show_video':
            self._stop_video_audio()

    def _release_linked_images(self):
        if self.pending or self.dialogue or self.transition.active or not self.dialogue_images:
            return
        had_video = False
        for index in sorted(set(self.dialogue_images), reverse=True):
            if 0 <= index < len(self.images):
                if self.images[index].get('type') == 'show_video':
                    had_video = True
                self.images.pop(index)
        self.dialogue_images.clear()
        if had_video:
            self._stop_video_audio()

    def _release_black(self):
        if self.pending or self.dialogue or not self.transition.holding:
            return
        self.transition.fade_in(AUTO_FADE_IN)

    def _hero_fade(self, seconds, target):
        if seconds <= 0 or abs(self.hero_alpha - target) < 1e-09:
            self.hero_alpha = target
            self.hero_hidden = target <= 0
            self.hero_fade = None
            return
        if target > 0:
            self.hero_hidden = False
        self.hero_fade = [0.0, seconds, self.hero_alpha, target]
        self.player.moving = False

    def _update_hero_fade(self, dt):
        # Плавное исчезновение/появление героя. True — только что закончилось.
        if not self.hero_fade:
            return False
        elapsed, duration, start, target = self.hero_fade
        elapsed += max(0.0, dt)
        ratio = min(1.0, elapsed / duration)
        self.hero_alpha = start + (target - start) * ratio
        if ratio >= 1.0 - 1e-09:
            self.hero_alpha = target
            self.hero_hidden = target <= 0
            self.hero_fade = None
            return True
        self.hero_fade[0] = elapsed
        return False

    def _linked(self):
        if len(self.pending) < 2 or self.pending[0].get('type') != 'and':
            return False
        if time.monotonic() < self.wait_until:
            return False
        return not (self.dialogue and self.pending[1].get('type') == 'hide_image')

    def _busy(self):
        return bool(self.dialogue or self.scene_open() or self.transition.active or self.hero_fade or self.save_request is not None or time.monotonic() < self.wait_until)

    def _run_instant(self, c):
        kind = c.get('type')
        if kind in ('switch', 'self_switch'):
            states = self.flags if kind == 'switch' else self.self_flags
            key = c['flag'] if kind == 'switch' else self.event_key + ':' + c['flag']
            states[key] = not states.get(key, False) if c['operation'] == 'toggle' else c['operation'] == 'on'
        elif kind == 'variable':
            key = 'var:' + c['var']
            current = self.flags.get(key, 0)
            amount = int(c.get('value', 0))
            if c['operation'] == 'set':
                current = amount
            elif c['operation'] == 'add':
                current += amount
            else:
                current -= amount
            self.flags[key] = max(-VAR_LIMIT, min(VAR_LIMIT, current))
        elif kind in ('give_item', 'take_item'):
            self.change_item(c['item'], int(c.get('count', 1)) * (1 if kind == 'give_item' else -1))

    def item_count(self, key):
        return int(self.flags.get('item:' + key, 0))

    def change_item(self, key, amount):
        item = self.project.get('items', {}).get(key)
        if item is None:
            return
        limit = int(item.get('stack', 99))
        self.flags['item:' + key] = max(0, min(limit, self.item_count(key) + int(amount)))

    def use_item(self, key):
        item = self.project.get('items', {}).get(key)
        if item is None or self.item_count(key) <= 0 or not item.get('on_use'):
            return False
        if item.get('consume', True):
            self.change_item(key, -1)
        self.event_key = 'item:' + key
        self.last_kind = ''
        self.pending = copy.deepcopy(item['on_use'])
        self.advance()
        return True

    def advance(self):
        if self.wait_until and time.monotonic() >= self.wait_until:
            self.wait_until = 0.0
        processed = 0
        while self.pending and (self._linked() or not self._busy()):
            processed += 1
            if processed > 10000:
                raise RuntimeError('Too many event commands in one interaction')
            c = self.pending.pop(0)
            if c.get('type') == 'parallel':
                instant = [copy.deepcopy(i) for i in c['commands'] if i.get('type') in PARALLEL_INSTANT]
                chain = []
                for item in c['commands']:
                    if item.get('type') in PARALLEL_INSTANT:
                        continue
                    if chain:
                        chain.append(dict(type='and'))
                    chain.append(copy.deepcopy(item))
                self.pending = instant + chain + self.pending
                continue
            if c.get('type') == 'and':
                skipped = False
                while self.pending and self.pending[0].get('type') in PARALLEL_INSTANT:
                    self._run_instant(self.pending.pop(0))
                    skipped = True
                if not self.pending:
                    if not skipped:
                        raise ValueError('После «Одновременно (И)» нет команды. Добавьте после неё текст, картинку, звук или другую команду')
                    continue
                following = self.pending[0].get('type')
                if following not in AND_TARGETS:
                    raise ValueError('После «Одновременно (И)» используйте текст, выбор, звук, картинку, видео, героя или затемнение/осветление. Сейчас после неё идёт команда «' + str(following) + '»')
                if following in ('text', 'choice'):
                    if self.dialogue:
                        raise ValueError('Нельзя показывать два текста одновременно')
                    if self.last_kind in MEDIA_KINDS and self.images:
                        self.dialogue_images.append(len(self.images) - 1)
                c = self.pending.pop(0)
            kind = c['type']
            if kind == 'text':
                self.speaker = c.get('speaker')
                if c.get('cast') is not None:
                    self.set_cast(c['cast'])
                self.dialogue = pages(self.root, self.project, self.fill_vars(self.tr(c.get('name', ''))), self.fill_vars(self.tr(c.get('text', ''))), c.get('style'), c.get('face'))
                self.page_started = time.monotonic()
                self._play_voice(c)
            elif kind == 'choice':
                self.speaker = None
                self.begin_choice(c)
            elif kind == 'show_portrait':
                src = resolve_portrait(self.project, c.get('portrait'), c.get('preset'))
                if src is not None:
                    item = dict(char=c['portrait']['id'], src=src)
                    index = next((i for i, o in enumerate(self.portraits) if o['char'] == item['char']), None)
                    if index is None:
                        self.portraits.append(item)
                    else:
                        self.portraits[index] = item
            elif kind == 'hide_portrait':
                if c.get('char') == 'all':
                    self.portraits = []
                else:
                    self.portraits = [o for o in self.portraits if o['char'] != c.get('char')]
            elif kind in ('switch', 'self_switch'):
                states = self.flags if kind == 'switch' else self.self_flags
                key = c['flag'] if kind == 'switch' else self.event_key + ':' + c['flag']
                states[key] = not states.get(key, False) if c['operation'] == 'toggle' else c['operation'] == 'on'
            elif kind == 'variable':
                key = 'var:' + c['var']
                current = self.flags.get(key, 0)
                amount = int(c.get('value', 0))
                if c['operation'] == 'set':
                    current = amount
                elif c['operation'] == 'add':
                    current += amount
                else:
                    current -= amount
                self.flags[key] = max(-VAR_LIMIT, min(VAR_LIMIT, current))
            elif kind in ('give_item', 'take_item'):
                self.change_item(c['item'], int(c.get('count', 1)) * (1 if kind == 'give_item' else -1))
            elif kind == 'if':
                branch = 'then' if condition_ok(c['condition'], self.flags, self.self_flags, self.event_key) else 'else'
                self.pending = copy.deepcopy(c[branch]) + self.pending
            elif kind == 'transfer':
                duration = self.project.get('transition_seconds', 0.25)
                if c.get('fade', True) and duration > 0 and (not self.transition.holding):
                    self.player.moving = False
                    self.transition.start(c, duration)
                else:
                    self._transfer(c)
            elif kind == 'hide_hero':
                self._hero_fade(float(c.get('seconds', 0)), 0.0)
            elif kind == 'show_hero':
                self._hero_fade(float(c.get('seconds', 0)), 1.0)
            elif kind == 'fade_out':
                if self.transition.fade_out(float(c.get('seconds', 0.5))):
                    self.player.moving = False
            elif kind == 'fade_in':
                self.transition.fade_in(float(c.get('seconds', 0.5)))
            elif kind == 'wait':
                self.wait_until = time.monotonic() + float(c.get('seconds', 1.0))
                self.player.moving = False
            elif kind == 'sound':
                self._play_sound(c)
            elif kind == 'save_game':
                self.player.moving = False
                self.save_request = dict(mode=c.get('mode', 'window'), slot=int(c.get('slot', 1)))
            elif kind == 'show_video':
                if self.video_callback:
                    self.video_callback(c['file'], c.get('fit', 'auto'))
                else:
                    item = dict(c)
                    item['shown_at'] = time.monotonic()
                    item['event'] = self.event_key
                    self.images.append(item)
                    if self.dialogue:
                        self.dialogue_images.append(len(self.images) - 1)
                    self._play_video_audio(c['file'])
            elif kind == 'show_image':
                self._replace_event_images()
                item = dict(c)
                item['shown_at'] = time.monotonic()
                item['event'] = self.event_key
                self.images.append(item)
                if self.dialogue:
                    self.dialogue_images.append(len(self.images) - 1)
                self.event_cooldown[self.event_key] = time.monotonic() + 2.0
            elif kind == 'interactive':
                self.open_scene(c)
            elif kind == 'scene_resume':
                self.resume_scene()
            elif kind == 'hide_image':
                self._hide_last_image()
            self.last_kind = kind
        self._release_linked_images()
        self._release_black()

    def video_finished(self):
        for index in range(len(self.images) - 1, -1, -1):
            if self.images[index].get('type') == 'show_video':
                self.images.pop(index)
                self.dialogue_images = [i for i in self.dialogue_images if i != index]
                break
        self._stop_video_audio()
        self.advance()

    def _play_sound(self, c):
        try:
            from engine.menu import play_file, level
            gain = max(0, min(100, int(c.get('volume', 100)))) / 100
            if level('sfx') * gain < 0.999:
                play_file(c['file'], 'sfx', gain)
                return
            if os.name == 'nt':
                import winsound
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC
                winsound.PlaySound(c['file'], flags)
        except Exception as exc:
            print('Sound error:', exc)

    def _play_video_audio(self, file):
        try:
            self._stop_video_audio()
            from imageio_ffmpeg import get_ffmpeg_exe
            ffmpeg = get_ffmpeg_exe()
            handle = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
            handle.close()
            command = [ffmpeg, '-y', '-nostdin', '-i', file, '-vn', '-map', '0:a:0?', '-acodec', 'pcm_s16le', '-ar', '44100', '-ac', '2', handle.name]
            result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=False)
            if result.returncode != 0:
                raise RuntimeError((result.stderr or '').strip()[-500:])
            self.video_audio = handle.name
            from engine.menu import play_video_audio
            if not play_video_audio(handle.name) and os.name == 'nt':
                import winsound
                winsound.PlaySound(handle.name, winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception as exc:
            self.video_audio = None
            print('Video audio error:', exc)

    def _stop_video_audio(self):
        if not self.video_audio:
            return
        try:
            from engine.menu import stop_video_audio
            stop_video_audio()
            if os.name == 'nt':
                import winsound
                winsound.PlaySound(None, 0)
            os.remove(self.video_audio)
        except Exception:
            pass
        self.video_audio = None

    def scene_open(self):
        return self.scene_view is not None and not self.scene_view.get('paused', False)

    def scene_visible(self):
        from engine import hotspots
        view = self.scene_view
        return hotspots.visible(view['cmd'], self.flags, self.self_flags, view['key'])

    def open_scene(self, c):
        self.player.moving = False
        self.scene_view = dict(cmd=copy.deepcopy(c), hover=None, paused=False, key=self.event_key)
        if c.get('auto_close') and not self.scene_visible():
            self.scene_view = None

    def resume_scene(self):
        view = self.scene_view
        if view is None:
            return
        view['paused'] = False
        if view['cmd'].get('auto_close') and not self.scene_visible():
            self.scene_view = None
            self.interact_cooldown = time.monotonic() + 0.35

    def scene_hit(self, pos, size):
        from engine import hotspots
        if not self.scene_open() or self.images:
            return None
        background = hotspots.load(self.scene_view['cmd'].get('background'))
        if background is None:
            return None
        f, ox, oy = hotspots.geometry(background, size)[:3]
        return hotspots.pick(self.scene_view['cmd']['layers'], self.scene_visible(), pos, f, ox, oy)

    def scene_hover(self, pos, size):
        if self.scene_view is None:
            return None
        index = self.scene_hit(pos, size)
        self.scene_view['hover'] = index
        return index

    def scene_click(self, pos, size):
        if not self.scene_open() or self.dialogue or self.transition.active:
            return
        if self.images:
            self._hide_last_image()
            return
        index = self.scene_hit(pos, size)
        if index is None:
            return
        view = self.scene_view
        layer = view['cmd']['layers'][index]
        if layer.get('once'):
            from engine import hotspots
            self.flags[hotspots.hidden_key(view['key'], index)] = True
        view['paused'] = True
        view['hover'] = None
        self.pending = copy.deepcopy(layer.get('commands', [])) + [dict(type='scene_resume')] + self.pending
        self.advance()

    def close_scene(self):
        if not self.scene_open() or self.dialogue:
            return
        if self.images:
            self._hide_last_image()
            return
        self.scene_view = None
        self.interact_cooldown = time.monotonic() + 0.35
        self.advance()


    def reach_clear(self, x1, y1, x2, y2):
        if not self.map.get('reach_frames'):
            return True
        return not reach_blocked(self.map, x1, y1, x2, y2)

    def interact(self):
        if self.transition.active or self.wait_until:
            return
        if self.dialogue:
            if self.typed_chars() is not None:
                self.page_started = -1000000000.0
                return
            if self.choice is not None and len(self.dialogue) == 1:
                self.finish_choice(self.choice['branches'][self.choice['index']])
                return
            self.dialogue.pop(0)
            if self.dialogue:
                self.page_started = time.monotonic()
            if not self.dialogue:
                self.interact_cooldown = time.monotonic() + 0.35
                self.advance()
            return
        if self.scene_view is not None:
            if self.scene_open() and self.images:
                self._hide_last_image()
                self.interact_cooldown = time.monotonic() + 0.2
            return
        if self.transition.holding:
            return
        if time.monotonic() < self.interact_cooldown:
            return
        p = self.player
        t = self.map['tile_size']
        vx, vy = {0: (0, 1), 1: (-1, 0), 2: (1, 0), 3: (0, -1)}[p.direction]
        cx = int((p.x - vx) // t)
        cy = int((p.y - vy) // t)
        front = (cx + vx, cy + vy)
        ahead_x = p.x + vx * t * 0.3
        ahead_y = p.y + vy * t * 0.3
        in_front = []
        underfoot = []
        default_reach = self.project.get('reach', 1)

        def within(left, top, right, bottom, limit):
            if vx:
                near, far, s = (left, right, p.x) if vx > 0 else (-right, -left, -p.x)
            else:
                near, far, s = (top, bottom, p.y) if vy > 0 else (-bottom, -top, -p.y)
            return s < far and max(0.0, near - s) <= limit + 1e-6
        for e in self.map['events']:
            pg = active_page(e, self.flags, self.self_flags, self.map_id + ':' + e['id'])
            if not pg or pg['trigger'] != 'action':
                continue
            ex, ey = self.npcs.position(e)
            origin = (int(ex // t), int(ey // t))
            distance = math.hypot(ex - p.x, ey - p.y)
            value = float(e.get('reach', default_reach))
            cells = max(1, int(math.ceil(value - 1e-9)))
            strict = value < 1 or abs(value - round(value)) > 1e-9
            limit = value * t
            fronts = [(front[0] + vx * k, front[1] + vy * k) for k in range(cells)]
            if is_area(e):
                left, top, right, bottom = rect(e, origin[0], origin[1], t)
                near = (min(max(p.x, left), right), min(max(p.y, top), bottom))
                if any((covers(e, origin[0], origin[1], f[0], f[1]) for f in fronts)):
                    if (not strict or within(left, top, right, bottom, limit)) and self.reach_clear(p.x, p.y, near[0], near[1]):
                        in_front.append((distance, e))
                elif left <= ahead_x < right and top <= ahead_y < bottom:
                    underfoot.append((distance, e))
                elif any((left <= p.x + vx * t * (1.05 + k) < right and top <= p.y + vy * t * (1.05 + k) < bottom for k in range(cells))):
                    if (not strict or within(left, top, right, bottom, limit)) and self.reach_clear(p.x, p.y, near[0], near[1]):
                        in_front.append((distance, e))
            elif origin in fronts:
                if (not strict or within(origin[0] * t, origin[1] * t, (origin[0] + 1) * t, (origin[1] + 1) * t, limit)) and self.reach_clear(p.x, p.y, ex, ey):
                    in_front.append((distance, e))
            elif origin == (cx, cy) and (distance <= t * 0.6 or (ex - p.x) * vx + (ey - p.y) * vy >= -t * 0.15):
                underfoot.append((distance, e))
        pool = in_front or underfoot
        event = min(pool, key=lambda item: item[0])[1] if pool else None
        if event is not None:
            key = self.map_id + ':' + event['id']
            if self.images and self.images[-1].get('event') == key:
                for index in range(len(self.images) - 1, -1, -1):
                    if self.images[index].get('event') == key:
                        self.images.pop(index)
                        self.dialogue_images = [i for i in self.dialogue_images if i != index]
                        break
                self.event_cooldown[key] = time.monotonic() + 2.0
                return
            self.start(event)

    def clear_idle_cast(self):
        if not self.portraits or self.pending or self.dialogue or self.choice is not None or self.wait_until or self.transition.active:
            return False
        if self._busy():
            return False
        self.portraits = []
        return True

    def _voice_gain(self):
        try:
            from engine.menu import level
            return max(0.0, min(1.0, float(level('voice'))))
        except Exception:
            return 1.0

    def _stop_voice(self):
        if self.voice is None:
            return
        try:
            from engine import audio
            mixer = audio.engine()
            if mixer is not None and isinstance(self.voice, audio.Voice):
                mixer.stop(self.voice)
                self.voice = None
                return
        except Exception:
            pass
        try:
            if hasattr(self.voice, 'stop'):
                self.voice.stop()
        except Exception:
            pass
        self.voice = None

    def _play_voice(self, c):
        self._stop_voice()
        voice = c.get('voice')
        if not isinstance(voice, dict) or not voice:
            return
        language = getattr(self, 'voice_language', '') or self.language or self.project.get('main_language') or 'ru'
        value = voice.get(language)
        if not value:
            return
        path = value if os.path.isabs(value) else os.path.join(str(self.root), value)
        if not os.path.isfile(path):
            return
        gain = self._voice_gain()
        if gain <= 0.0:
            return
        try:
            from engine import audio
            mixer = audio.engine()
            if mixer is not None:
                data = audio.decode(path)
                if data is not None:
                    self.voice = mixer.play(data, False, gain)
                    return
        except Exception as exc:
            print('Voice error:', exc)
        try:
            import pygame
            sound = pygame.mixer.Sound(path)
            sound.set_volume(gain)
            sound.play()
            self.voice = sound
        except Exception as exc:
            print('Voice error:', exc)

    def update(self, keys, dt, size, collisions):
        self.clear_idle_cast()
        if self.voice is not None and not self.dialogue:
            self._stop_voice()
        if self._update_hero_fade(dt) and not self.transition.active and (not self.wait_until) and (not self.dialogue):
            self.advance()
        if self.wait_until:
            if time.monotonic() < self.wait_until:
                self.npcs.update(dt, size)
                return
            self.advance()
            if self.wait_until:
                return
        if self.transition.active:
            if self.transition.update(dt, self._transfer):
                self.advance()
            return
        if self.dialogue:
            self.player.moving = False
            return
        if self.scene_view is not None:
            self.player.moving = False
            return
        if self.images:
            self.player.moving = False
            return
        self.npcs.update(dt, size)
        if self.hero_hidden or self.hero_fade or self.transition.holding:
            self.player.moving = False
            return
        m = self.collision_map()
        m['_bodies'] = self.npcs.bodies()
        self.player.step(keys, dt, size, m, self.project, collisions)
        t = m['tile_size']
        location = (self.map_id, int(self.player.x // t), int(self.player.y // t))
        cover = self.touch_cover(location[1], location[2], self.player.x, self.player.y)
        self.touching &= cover
        if location != self.touch_lock:
            self.touch_lock = None
            for e in m['events']:
                pg = active_page(e, self.flags, self.self_flags, self.map_id + ':' + e['id'])
                if pg and pg['trigger'] == 'touch' and (e['id'] in cover) and (e['id'] not in self.touching):
                    if time.monotonic() < self.event_cooldown.get(self.map_id + ':' + e['id'], 0.0):
                        continue
                    self.touch_lock = location
                    self.touching.add(e['id'])
                    self.start(e)
                    break
