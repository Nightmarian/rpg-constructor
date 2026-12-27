import math
import threading
import time
from queue import Queue, Empty, Full
import imageio.v2 as imageio
from PIL import Image, ImageChops, ImageDraw, ImageFont
from engine.resources import Resources
from engine.render_cache import RenderCache
from engine.text import path
from engine.dialogue_style import resolve, rgb
from engine.faces import cell
from engine.portraits import render as render_portrait, DIM_DEFAULT
from engine.layers import stack as layer_stack
from project.schema import active_page

BIG_OBJECT = 4000000
ZDEFAULT = {'below': -100, 'normal': 0, 'above': 100}

def z_of(od):
    z = od.get('z')
    return z if z is not None else ZDEFAULT.get(od.get('layer', 'normal'), 0)
BLENDS = {'multiply': ImageChops.multiply, 'screen': ImageChops.screen, 'add': ImageChops.add}

class VideoBuffer:

    def __init__(self, file):
        self.file = file
        self.queue = Queue(maxsize=30)
        self.reader = imageio.get_reader(file)
        meta = self.reader.get_meta_data()
        self.fps = float(meta.get('fps', 24) or 24)
        self.thread = threading.Thread(target=self._fill, daemon=True)
        self.thread.start()

    def _fill(self):
        try:
            for frame in self.reader:
                image = Image.fromarray(frame).convert('RGB')
                while True:
                    try:
                        self.queue.put_nowait(image)
                        break
                    except Full:
                        time.sleep(0.01)
        except Exception:
            pass

    def next_frame(self):
        try:
            return self.queue.get_nowait()
        except Empty:
            return None

    def close(self):
        try:
            self.reader.close()
        except Exception:
            pass

class Scene:

    def __init__(self, root, p):
        self.root = root
        self.resources = Resources(p['profiles'])
        self.backgrounds = {}
        self.bg_alpha = {}
        self.bg_scaled = {}
        self.layer_cache = {}
        self.fonts = {}
        self.face_cache = {}
        self.cache = RenderCache()
        self.image_cache = {}
        self.video_cache = {}
        self.picture_cache = {}
        self.mask_cache = {}
        self.clock = time.monotonic()
        self.animate = False
        for mid, m in p['maps'].items():
            raw = Image.open(m['image']) if m.get('image') else None
            image = raw.convert('RGB') if raw is not None else None
            if image is not None and m.get('image_size') and (list(image.size) != m['image_size']):
                raise ValueError('Background dimensions changed: ' + mid)
            if raw is not None and ('A' in raw.getbands() or 'transparency' in raw.info):
                rgba = raw.convert('RGBA')
                if rgba.getchannel('A').getextrema()[0] < 255:
                    self.bg_alpha[mid] = rgba
            self.backgrounds[mid] = image
        ImageFont.truetype(path(root, p), int(p['font_size']))

    def size(self, p, mid):
        im = self.backgrounds[mid]
        m = p['maps'][mid]
        return im.size if im is not None else (m['width'] * m['tile_size'], m['height'] * m['tile_size'])

    def image(self, item):
        key = item['file']
        if key not in self.image_cache:
            source = Image.open(item['file'])
            if getattr(source, 'is_animated', False):
                frames = []
                durations = []
                for index in range(source.n_frames):
                    source.seek(index)
                    frames.append(source.convert('RGBA'))
                    durations.append(max(0.02, source.info.get('duration', 100) / 1000))
                self.image_cache[key] = (frames, durations)
            else:
                self.image_cache[key] = ([source.convert('RGBA')], [0.0])
        frames, durations = self.image_cache[key]
        if len(frames) > 1:
            elapsed = max(0.0, time.monotonic() - item.get('shown_at', time.monotonic()))
            total = sum(durations)
            position = elapsed % total
            passed = 0.0
            for frame, duration in zip(frames, durations):
                passed += duration
                if position < passed:
                    return frame
            return frames[-1]
        return frames[0]

    def video(self, item, size):
        key = item['file']
        entry = self.video_cache.get(key)
        if not isinstance(entry, dict):
            entry = {'buffer': VideoBuffer(key), 'last': 0.0, 'frame': None, 'size': None, 'resized': None}
            self.video_cache[key] = entry
        now = time.monotonic()
        if entry['frame'] is None or now - entry['last'] >= 1 / entry['buffer'].fps:
            frame = entry['buffer'].next_frame()
            if frame is not None:
                entry['frame'] = frame
                entry['last'] = now
                entry['size'] = None
        if entry['frame'] is None:
            entry['frame'] = Image.new('RGB', size, (0, 0, 0))
        return entry['frame'], entry

    def media(self, item, size):
        if item['type'] == 'show_video':
            return self.video(item, size)
        return self.image(item), None

    def resolve_fit(self, item, picture, size):
        fit = item.get('fit', 'auto')
        if fit != 'auto':
            return fit
        w, h = size
        ratio = (picture.width / max(1, picture.height)) / (w / max(1, h))
        return 'cover' if abs(ratio - 1.0) <= 0.15 else 'fit'

    def picture_geometry(self, item, picture, size):
        w, h = size
        fit = self.resolve_fit(item, picture, size)
        if fit == 'stretch':
            return w, h, 0, 0
        if fit == 'cover':
            factor = max(w / picture.width, h / picture.height)
        else:
            factor = min(w / picture.width, h / picture.height)
        pw = max(1, round(picture.width * factor))
        ph = max(1, round(picture.height * factor))
        px = (w - pw) // 2
        py = (h - ph) // 2
        return pw, ph, px, py

    def blit(self, out, sprite, x, y, opacity=1.0, blend='normal'):
        w, h = sprite.size
        l = max(0, x)
        t = max(0, y)
        r = min(out.width, x + w)
        b = min(out.height, y + h)
        if r <= l or b <= t:
            return
        if (l, t, r, b) != (x, y, x + w, y + h):
            sprite = sprite.crop((l - x, t - y, r - x, b - y))
        alpha = sprite.getchannel('A')
        if opacity < 1.0:
            alpha = alpha.point([round(v * opacity) for v in range(256)])
        color = sprite.convert('RGB')
        if blend in BLENDS:
            color = BLENDS[blend](out.crop((l, t, r, b)), color)
        out.paste(color, (l, t), alpha)

    def auto_frame(self, key, frame):
        spec = self.resources.specs.get(key)
        fps = spec.get('auto_fps', 0) if spec else 0
        if self.animate and fps > 0:
            return int(self.clock * fps)
        return frame

    def put(self, out, sprite, left, top, dw, dh, opacity=1.0, blend='normal'):
        l = max(0, left)
        t = max(0, top)
        r = min(out.width, left + dw)
        b = min(out.height, top + dh)
        if r <= l or b <= t:
            return
        if dw * dh <= BIG_OBJECT:
            piece = self.cache.sprite(sprite, (dw, dh))
            px, py = left, top
        else:
            box = ((l - left) * sprite.width / dw, (t - top) * sprite.height / dh, (r - left) * sprite.width / dw, (b - top) * sprite.height / dh)
            piece = sprite.transform((r - l, b - t), Image.Transform.EXTENT, box, Image.Resampling.NEAREST)
            px, py = l, t
        self.blit(out, piece, px, py, opacity, blend)

    def object_op(self, o, od, x, y, sx, sy):
        sprite, anchor = self.resources.sprite(od['profile'], 0, self.auto_frame(od['profile'], od.get('frame', 0)))
        if sprite is None:
            return None
        dw = max(1, round(sprite.width * sx))
        dh = max(1, round(sprite.height * sy))
        left = round((o['x'] - x - anchor[0]) * sx)
        top = round((o['y'] - y - anchor[1]) * sy)
        return ('put', sprite, left, top, dw, dh, od.get('opacity', 1.0), od.get('blend', 'normal'))

    def object(self, out, o, od, x, y, sx, sy):
        op = self.object_op(o, od, x, y, sx, sy)
        if op is not None:
            self.put(out, *op[1:])

    def layer_frames(self, layer):
        n = max(1, int(layer.get('frames', 1)))
        key = (layer.get('file'), n)
        if key not in self.layer_cache:
            try:
                source = Image.open(layer['file'])
                if getattr(source, 'is_animated', False) and n == 1:
                    frames = []
                    durations = []
                    for index in range(source.n_frames):
                        source.seek(index)
                        frames.append(source.convert('RGBA'))
                        durations.append(max(0.02, source.info.get('duration', 100) / 1000))
                else:
                    sheet = source.convert('RGBA')
                    fw = max(1, sheet.width // n)
                    frames = [sheet.crop((i * fw, 0, (i + 1) * fw, sheet.height)) for i in range(n)]
                    durations = None
                self.layer_cache[key] = (frames, durations)
            except Exception:
                self.layer_cache[key] = None
        return self.layer_cache[key]

    def layer_frame(self, layer, frames, durations):
        if len(frames) == 1:
            return frames[0]
        if durations:
            position = self.clock % sum(durations)
            passed = 0.0
            for frame, duration in zip(frames, durations):
                passed += duration
                if position < passed:
                    return frame
            return frames[-1]
        fps = max(0.1, float(layer.get('fps', 8)))
        return frames[int(self.clock * fps) % len(frames)]

    def draw_layer(self, out, layer, x, y, sx, sy):
        if layer.get('kind') != 'image' or not layer.get('visible', True):
            return
        data = self.layer_frames(layer)
        if data is None:
            return
        frames, durations = data
        frame = self.layer_frame(layer, frames, durations)
        scale = max(0.01, float(layer.get('scale', 1.0)))
        tile_w = frame.width * scale * sx
        tile_h = frame.height * scale * sy
        if tile_w < 2 or tile_h < 2:
            return
        k = float(layer.get('parallax', 1.0))
        t = self.clock
        px = (layer.get('offset_x', 0.0) + layer.get('scroll_x', 0.0) * t - x * k) * sx
        py = (layer.get('offset_y', 0.0) + layer.get('scroll_y', 0.0) * t - y * k) * sy
        repeat = layer.get('repeat', 'none')
        rx = repeat in ('x', 'both')
        ry = repeat in ('y', 'both')
        if rx:
            px = px % tile_w - tile_w
        if ry:
            py = py % tile_h - tile_h
        cols = max(1, math.ceil((out.width - px) / tile_w)) if rx else 1
        rows = max(1, math.ceil((out.height - py) / tile_h)) if ry else 1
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
                self.put(out, frame, left, top, dw, dh, opacity, blend)

    def alpha_background(self, mid, sx, sy):
        key = (mid, round(sx, 4), round(sy, 4))
        if key not in self.bg_scaled:
            if len(self.bg_scaled) >= 3:
                self.bg_scaled.clear()
            rgba = self.bg_alpha[mid]
            tw = max(1, round(rgba.width * sx))
            th = max(1, round(rgba.height * sy))
            if tw * th > 12000000:
                self.bg_scaled[key] = None
            else:
                self.bg_scaled[key] = rgba.resize((tw, th), Image.Resampling.NEAREST)
        return self.bg_scaled[key]

    def compose_below(self, mid, size, box, stack, x, y, sx, sy):
        out = Image.new('RGB', size, (34, 38, 46))
        for layer in stack:
            if not layer.get('visible', True):
                continue
            if layer['kind'] == 'background':
                im = self.backgrounds[mid]
                if im is None:
                    continue
                rgba = self.bg_alpha.get(mid)
                if rgba is None:
                    out.paste(self.cache.background(im, mid, size, box), (0, 0))
                else:
                    scaled = self.alpha_background(mid, sx, sy)
                    if scaled is not None:
                        left = round(x * sx)
                        top = round(y * sy)
                        piece = scaled.crop((left, top, left + size[0], top + size[1]))
                    else:
                        piece = rgba.transform(size, Image.Transform.EXTENT, box, Image.Resampling.NEAREST)
                    self.blit(out, piece, 0, 0)
            else:
                self.draw_layer(out, layer, x, y, sx, sy)
        return out

    def plan(self, p, state, size=(960, 540), origin=None, view=None, grid=False, marks=False, editor=False):
        size = tuple(size)
        w, h = size
        mid = state['map_id']
        self.clock = 0.0 if editor else state.get('t', time.monotonic())
        self.animate = not editor
        m = p['maps'][mid]
        player = state['player']
        vw, vh = view or (960 / p['camera_zoom'], 960 * h / w / p['camera_zoom'])
        bw, bh = self.size(p, mid)
        focus_y = player['y']
        hero_sprite, hero_anchor = self.resources.sprite(p['hero'], player['direction'], 0)
        if hero_sprite is not None:
            focus_y = player['y'] - hero_anchor[1] + hero_sprite.height / 2
        if origin is not None:
            x, y = origin
        else:
            x = (bw - vw) / 2 if vw >= bw else max(0, min(bw - vw, player['x'] - vw / 2))
            y = (bh - vh) / 2 if vh >= bh else max(0, min(bh - vh, focus_y - vh / 2))
        sx = w / vw
        sy = h / vh
        x = round(x * sx) / sx
        y = round(y * sy) / sy
        box = (x, y, x + vw, y + vh)
        stack = layer_stack(m)
        split = next((i for i, l in enumerate(stack) if l['kind'] == 'actors'), len(stack))
        below = stack[:split]
        above = [l for l in stack[split + 1:] if l['kind'] == 'image']
        plain = len(below) == 1 and below[0]['kind'] == 'background' and below[0].get('visible', True) and mid not in self.bg_alpha
        ops = [('base', plain, mid, box, below, x, y, sx, sy)]
        t = m['tile_size']
        defs = p.get('object_defs', {})
        objs = []
        for o in m.get('objects', []):
            od = defs.get(o['def'])
            if od is not None:
                objs.append((o['y'] + od.get('sort_offset', 0) + o.get('sort_offset', 0), o, od))
        objs.sort(key=lambda item: (z_of(item[2]), item[0]))
        actors = []
        for e in m['events']:
            pg = active_page(e, state['flags'], state['self_flags'], mid + ':' + e['id'])
            if editor and (not pg):
                pg = e['pages'][0] if e['pages'] else None
            if pg:
                n = state.get('actors', {}).get(e['id'], {}) if not editor else {}
                actors.append((n.get('y', (e['y'] + 0.85) * t), n.get('x', (e['x'] + 0.5) * t), pg['profile'], n.get('direction', pg['direction']), n.get('phase', 0) if n.get('moving', False) else self.auto_frame(pg['profile'], pg['frame']), None, 1.0))
        if marks:
            rects = [(round((cx * t - x) * sx), round((cy * t - y) * sy), round(((cx + 1) * t - x) * sx), round(((cy + 1) * t - y) * sy)) for cx, cy in m['blocked']]
            ops.append(('marks', rects))
        if grid:
            lines = []
            for cx in range(max(0, int(x // t)), min(m['width'], int((x + vw) // t) + 1) + 1):
                xx = round((cx * t - x) * sx)
                lines.append((xx, 0, xx, h))
            for cy in range(max(0, int(y // t)), min(m['height'], int((y + vh) // t) + 1) + 1):
                yy = round((cy * t - y) * sy)
                lines.append((0, yy, w, yy))
            ops.append(('grid', lines))
        if editor:
            hero_alpha = 1.0
        elif state.get('hero_hidden', False):
            hero_alpha = 0.0
        else:
            hero_alpha = min(1.0, max(0.0, state.get('hero_alpha', 1.0)))
        if hero_alpha > 0:
            actors.append((player['y'], player['x'], p['hero'], player['direction'], player['phase'] if player['moving'] else 0, None, hero_alpha))

        def actor_op(ay, ax, key, direction, frame, alpha):
            sprite, anchor = self.resources.sprite(key, direction, frame)
            if sprite is None:
                return None
            sw, sh = sprite.size
            left = round((ax - x - anchor[0]) * sx)
            top = round((ay - y - anchor[1]) * sy)
            return ('actor', sprite, left, top, max(1, round(sw * sx)), max(1, round(sh * sy)), alpha)
        queue = sorted(actors, key=lambda a: a[0])
        done = [False] * len(objs)

        def over(item, ay):
            layer = item[2].get('layer', 'normal')
            return layer == 'above' or (layer == 'normal' and item[0] > ay)

        def actor_box(ay, ax, key, direction, frame):
            sprite, anchor = self.resources.sprite(key, direction, frame)
            if sprite is None:
                return None
            left = round((ax - x - anchor[0]) * sx)
            top = round((ay - y - anchor[1]) * sy)
            return (left, top, left + max(1, round(sprite.width * sx)), top + max(1, round(sprite.height * sy)))

        def object_box(item):
            o, od = item[1], item[2]
            sprite, anchor = self.resources.sprite(od['profile'], 0, self.auto_frame(od['profile'], od.get('frame', 0)))
            if sprite is None:
                return None
            left = round((o['x'] - x - anchor[0]) * sx)
            top = round((o['y'] - y - anchor[1]) * sy)
            return (left, top, left + max(1, round(sprite.width * sx)), top + max(1, round(sprite.height * sy)))

        def touches(first_box, second_box):
            if first_box is None or second_box is None:
                return False
            return first_box[0] < second_box[2] and second_box[0] < first_box[2] and first_box[1] < second_box[3] and second_box[1] < first_box[3]

        def add_object(item):
            op = self.object_op(item[1], item[2], x, y, sx, sy)
            if op is not None:
                ops.append(op)
        for actor in queue:
            ay, ax, key, direction, frame, _, alpha = actor
            first = next((i for i, item in enumerate(objs) if not done[i] and over(item, ay)), len(objs))
            hero_box = actor_box(ay, ax, key, direction, frame)
            for i, item in enumerate(objs):
                if done[i]:
                    continue
                if i < first or (not over(item, ay) and touches(hero_box, object_box(item))):
                    add_object(item)
                    done[i] = True
            op = actor_op(ay, ax, key, direction, frame, alpha)
            if op is not None:
                ops.append(op)
        for i, item in enumerate(objs):
            if not done[i]:
                add_object(item)
        for layer in above:
            ops.append(('layer', layer, x, y, sx, sy))
        fade = min(1.0, max(0.0, state.get('fade', 0.0))) if not editor else 0.0
        if fade:
            ops.append(('fade', fade))
        flash = min(1.0, max(0.0, state.get('flash', 0.0))) if not editor else 0.0
        if flash:
            ops.append(('flash', flash))
        if not editor and state.get('images'):
            ops.append(('pictures', list(state['images'])))
        shown = state.get('portraits')
        if shown and shown.get('items') and (not editor):
            speaker = shown.get('speaker') if state['dialogue'] else None
            ops.append(('portraits', self.portrait_ops(shown['items'], speaker, size, p.get('portrait_dim') or DIM_DEFAULT)))
        if state['dialogue'] and (not editor):
            ops.append(('dialogue', state['dialogue'][0], state.get('choice'), state.get('typed')))
        return dict(project=p, size=size, ops=ops)

    def paint(self, plan):
        p = plan['project']
        size = plan['size']
        w, h = size
        out = None
        for op in plan['ops']:
            kind = op[0]
            if kind == 'base':
                _, plain, mid, box, below, x, y, sx, sy = op
                im = self.backgrounds[mid]
                if plain:
                    out = self.cache.background(im, mid, size, box) if im is not None else Image.new('RGB', size, (34, 38, 46))
                else:
                    out = self.compose_below(mid, size, box, below, x, y, sx, sy)
            elif kind == 'marks':
                d = ImageDraw.Draw(out)
                for rect in op[1]:
                    d.rectangle(rect, outline=(245, 70, 70), width=2)
            elif kind == 'grid':
                d = ImageDraw.Draw(out)
                for line in op[1]:
                    d.line(line, fill=(100, 130, 150))
            elif kind == 'put':
                self.put(out, *op[1:])
            elif kind == 'actor':
                _, raw, left, top, dw, dh, alpha = op
                sprite = self.cache.sprite(raw, (dw, dh))
                if alpha >= 0.999:
                    out.paste(sprite, (left, top), sprite)
                else:
                    self.blit(out, sprite, left, top, alpha)
            elif kind == 'layer':
                self.draw_layer(out, *op[1:])
            elif kind == 'fade':
                out = out.point([round(v * (1 - op[1])) for v in range(256)] * 3)
            elif kind == 'flash':
                white = Image.new('RGB', out.size, (255, 255, 255))
                out = Image.blend(out, white, op[1])
            elif kind == 'pictures':
                self.paint_pictures(out, op[1], size)
            elif kind == 'portraits':
                for pic, left, top, _pw, _ph in op[1]:
                    out.paste(pic, (left, top), pic)
            elif kind == 'dialogue':
                self.dialogue(out, p, op[1], op[2], op[3])
        return out

    def paint_pictures(self, out, items, size):
        w, h = size
        for item in items:
            picture, entry = self.media(item, size)
            pw, ph, px, py = self.picture_geometry(item, picture, size)
            fit = self.resolve_fit(item, picture, size)
            if entry is not None:
                if entry.get('size') == (pw, ph) and entry.get('resized') is not None:
                    picture = entry['resized']
                else:
                    if picture.size != (pw, ph):
                        picture = picture.resize((pw, ph), Image.BILINEAR)
                    entry['resized'] = picture
                    entry['size'] = (pw, ph)
            else:
                key = (item['file'], pw, ph, fit)
                cached = self.picture_cache.get(key)
                if cached is None:
                    if picture.size != (pw, ph):
                        cached = picture.resize((pw, ph), Image.BILINEAR)
                    else:
                        cached = picture
                self.picture_cache[key] = cached
                picture = cached
            if fit == 'cover' and (pw > w or ph > h):
                left = max(0, (pw - w) // 2)
                top = max(0, (ph - h) // 2)
                picture = picture.crop((left, top, left + min(w, pw), top + min(h, ph)))
                px = 0
                py = 0
            alpha = 1.0
            if item.get('transition', 'fade') == 'fade':
                age = max(0.0, time.monotonic() - item.get('shown_at', time.monotonic()))
                alpha = min(1.0, age / max(0.05, item.get('duration', 0.5)))
            if alpha < 1.0:
                mask_key = (item['file'], picture.size, round(alpha * 255))
                mask = self.mask_cache.get(mask_key)
                if mask is None:
                    if entry is not None:
                        mask = Image.new('L', picture.size, int(255 * alpha))
                    else:
                        mask = picture.getchannel('A').point(lambda value: int(value * alpha))
                    self.mask_cache[mask_key] = mask
                out.paste(picture, (px, py), mask)
            else:
                out.paste(picture, (px, py))

    def draw(self, p, state, size=(960, 540), origin=None, view=None, grid=False, marks=False, editor=False):
        return self.paint(self.plan(p, state, size, origin, view, grid, marks, editor))

    def panel(self, image, box, radius, fill, edge, border, opacity):
        alpha = round(255 * opacity / 100)
        outline = edge if border else None
        if image.mode == 'RGBA':
            ImageDraw.Draw(image).rounded_rectangle(box, radius=radius, fill=fill + (alpha,), outline=outline + (255,) if outline else None, width=max(1, border))
            return
        if alpha >= 255:
            ImageDraw.Draw(image).rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=max(1, border))
            return
        layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle(box, radius=radius, fill=fill + (alpha,), outline=outline + (255,) if outline else None, width=max(1, border))
        image.paste(Image.alpha_composite(image.convert('RGBA'), layer).convert('RGB'))

    def portrait_ops(self, items, speaker, size, dim):
        ops = []
        for item in items:
            shade = dim if speaker is not None and item['char'] != speaker else None
            placed = render_portrait(item['src'], tuple(size), shade)
            if placed is None:
                continue
            pic, left, top = placed
            ops.append((pic, left, top, pic.width, pic.height))
        return ops

    def face(self, face, size):
        key = (face['file'], face['cols'], face['rows'], face['index'], size)
        if key not in self.face_cache:
            try:
                cut = cell(face['file'], face['cols'], face['rows'], face['index'])
                ratio = min(size / cut.width, size / cut.height)
                self.face_cache[key] = cut.resize((max(1, round(cut.width * ratio)), max(1, round(cut.height * ratio))), Image.Resampling.LANCZOS)
            except Exception:
                self.face_cache[key] = None
        return self.face_cache[key]

    def dialogue(self, image, p, page, choice=None, typed=None):
        style = page.get('style') or resolve(p)
        w, h = image.size
        factor = w / 960
        fs = max(8, round(p['font_size'] * factor))
        key = (path(self.root, p), fs)
        if key not in self.fonts:
            self.fonts[key] = ImageFont.truetype(*key)
        font = self.fonts[key]
        margin = round(style['margin'] * factor)
        box_h = round(style['height'] * factor)
        if style['position'] == 'top':
            top = margin
        elif style['position'] == 'center':
            top = (h - box_h) // 2
        else:
            top = h - margin - box_h
        radius = max(0, round(style['radius'] * factor))
        border = round(style['border_width'] * factor)
        if style['border_width'] > 0:
            border = max(1, border)
        fill = rgb(style['box_color'])
        edge = rgb(style['border_color'])
        self.panel(image, (margin, top, w - margin, top + box_h), radius, fill, edge, border, style['opacity'])
        d = ImageDraw.Draw(image)
        text_x = margin + round(24 * factor)
        face = page.get('face')
        if face:
            scale = factor
            size = max(8, round(min(style.get('face_size', 120), style['height'] - 24) * scale))
            picture = self.face(face, size)
            face_top = top + round(12 * scale)
            if style.get('face_side', 'left') == 'right':
                face_left = w - margin - round(12 * factor) - size
            else:
                face_left = margin + round(12 * factor)
                text_x = face_left + size + round(16 * factor)
            if picture is not None:
                image.paste(picture, (face_left + (size - picture.width) // 2, face_top + (size - picture.height) // 2), picture)
        y = top + round(12 * factor)
        if page['name']:
            d.text((text_x, y), page['name'], font=font, fill=rgb(style['name_color']))
        y += round(p['font_size'] * 1.5 * factor)
        remaining = typed
        for line in page['lines']:
            shown = line if remaining is None else line[:max(0, remaining)]
            d.text((text_x, y), shown, font=font, fill=rgb(style['text_color']))
            if remaining is not None:
                remaining -= len(line)
            y += round(p['font_size'] * 1.3 * factor)
        if choice and choice.get('labels'):
            labels = choice['labels']
            index = max(0, min(len(labels) - 1, choice.get('index', 0)))
            line = max(1, round(p['font_size'] * 1.5 * factor))
            inner = round(10 * factor)
            gap = round(8 * factor)
            above = style['position'] != 'top'
            room = top - 2 * gap if above else h - (top + box_h) - 2 * gap
            visible = max(1, min(len(labels), (room - 2 * inner) // line))
            start = max(0, min(index - visible // 2, len(labels) - visible))
            shown_labels = labels[start:start + visible]
            widest = max((font.getlength(label) for label in shown_labels))
            box_w = min(w - 2 * margin, round(widest) + inner * 4)
            x1 = w - margin
            x0 = x1 - box_w
            total = len(shown_labels) * line + 2 * inner
            if above:
                y1 = top - gap
                y0 = y1 - total
            else:
                y0 = top + box_h + gap
                y1 = y0 + total
            self.panel(image, (x0, y0, x1, y1), radius, fill, edge, border, style['opacity'])
            d = ImageDraw.Draw(image)
            for k, label in enumerate(shown_labels):
                yy = y0 + inner + k * line
                chosen = start + k == index
                if chosen:
                    d.rectangle((x0 + inner // 2, yy, x1 - inner // 2, yy + line - 1), fill=(52, 82, 135))
                d.text((x0 + inner * 2, yy + (line - fs) // 3), label, font=font, fill=(255, 255, 255) if chosen else (196, 206, 224))
