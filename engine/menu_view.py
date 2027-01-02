import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageSequence
from engine.text import path as font_path
from project.menu_config import ensure, SLOT_COUNT

PER_PAGE = 6
from engine.bindings import ACTIONS, Bindings

SETTINGS_SCREENS = ('settings', 'audio', 'video', 'keys')
SETTINGS_TITLES = {'settings': 'Настройки', 'audio': 'Звук', 'video': 'Экран', 'keys': 'Управление'}
VOLUME_ROWS = [('master', 'Общая громкость'), ('music', 'Музыка'), ('sfx', 'Звуки событий'), ('ui', 'Интерфейс (меню)'), ('video', 'Видео (отдельно)'), ('voice', 'Голос (реплики)')]


def sample_context():
    return dict(volumes=dict(master=100, music=100, sfx=100, ui=100, video=100), res='1920×1080', full=False, fps=False, limit='Авто', keys=Bindings().labels(), slot=0, capture=None)


def composite(layer, picture, left, top):
    x0 = max(0, -left)
    y0 = max(0, -top)
    x1 = min(picture.width, layer.width - left)
    y1 = min(picture.height, layer.height - top)
    if x1 > x0 and y1 > y0:
        layer.alpha_composite(picture.crop((x0, y0, x1, y1)), (left + x0, top + y0))


def rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


class MenuView:

    def __init__(self, root, project):
        self.root = root
        self.project = project
        self.fonts = {}
        self.images = {}
        self.back_cache = None

    @property
    def cfg(self):
        return ensure(self.project)

    def clear(self):
        self.images.clear()
        self.fonts.clear()
        self.back_cache = None

    def font(self, size):
        custom = self.cfg.get('font')
        from engine import language as game_language
        chosen = game_language.font_for(self.project)
        if chosen:
            custom = chosen
        if custom and os.path.isfile(custom):
            name = custom
        else:
            try:
                name = font_path(self.root, self.project)
            except Exception:
                name = None
        key = (name, size)
        if key not in self.fonts:
            try:
                self.fonts[key] = ImageFont.truetype(name, size)
            except Exception:
                try:
                    self.fonts[key] = ImageFont.load_default(size=size)
                except TypeError:
                    self.fonts[key] = ImageFont.load_default()
        return self.fonts[key]

    def anim(self, file):
        key = ('anim', file)
        if key not in self.images:
            result = None
            try:
                with Image.open(file) as im:
                    if getattr(im, 'n_frames', 1) > 1:
                        shrink = min(1.0, 1280 / im.width)
                        frames = []
                        for i, frame in enumerate(ImageSequence.Iterator(im)):
                            if i >= 300:
                                break
                            ms = max(20, int(frame.info.get('duration', 100) or 100))
                            picture = frame.convert('RGB')
                            if shrink < 1.0:
                                picture = picture.resize((max(1, round(picture.width * shrink)), max(1, round(picture.height * shrink))), Image.Resampling.BILINEAR)
                            frames.append((picture, ms))
                        if len(frames) > 1:
                            result = dict(frames=frames, total=sum(ms for _, ms in frames))
            except Exception:
                result = None
            self.images[key] = result
        return self.images[key]

    def is_animated(self):
        file = self.cfg['background'].get('file')
        return bool(file) and os.path.isfile(file) and self.anim(file) is not None

    def frame_at(self, seconds):
        data = self.anim(self.cfg['background']['file'])
        position = (seconds * 1000) % data['total']
        passed = 0
        for index, (picture, ms) in enumerate(data['frames']):
            passed += ms
            if position < passed:
                return index, picture
        return len(data['frames']) - 1, data['frames'][-1][0]

    def fit_rects(self, src, dst, fit):
        sw, sh = src
        dw, dh = dst
        if fit == 'auto':
            fit = 'cover' if abs((sw / sh) / (dw / dh) - 1.0) <= 0.15 else 'fit'
        if fit == 'stretch':
            return (0, 0, sw, sh), (0, 0, dw, dh)
        if fit == 'cover':
            k = max(dw / sw, dh / sh)
            vw = min(sw, round(dw / k))
            vh = min(sh, round(dh / k))
            return ((sw - vw) // 2, (sh - vh) // 2, vw, vh), (0, 0, dw, dh)
        k = min(dw / sw, dh / sh)
        w = max(1, round(sw * k))
        h = max(1, round(sh * k))
        return (0, 0, sw, sh), ((dw - w) // 2, (dh - h) // 2, w, h)

    def compose_bg(self, picture, size):
        bg = self.cfg['background']
        out = Image.new('RGB', size, rgb(bg['color']))
        src, dst = self.fit_rects(picture.size, size, bg.get('fit', 'auto'))
        piece = picture.crop((src[0], src[1], src[0] + src[2], src[1] + src[3])).resize((dst[2], dst[3]), Image.Resampling.BILINEAR)
        out.paste(piece, (dst[0], dst[1]))
        return out

    def thumb(self, file):
        try:
            key = ('thumb', str(file), os.path.getmtime(file))
        except OSError:
            return None
        if key not in self.images:
            for old in [k for k in self.images if isinstance(k, tuple) and k[0] == 'thumb' and k[1] == key[1]]:
                del self.images[old]
            try:
                with Image.open(file) as source:
                    self.images[key] = source.convert('RGB')
            except Exception:
                self.images[key] = None
        return self.images[key]

    def image(self, file):
        if not file:
            return None
        if file not in self.images:
            try:
                with Image.open(file) as source:
                    self.images[file] = source.convert('RGBA')
            except Exception:
                self.images[file] = None
        return self.images[file]

    def items(self, screen, labels=None, everything=False):
        result = self.items_raw(screen, labels, everything)
        if screen in ('title', 'pause'):
            return result
        table = self.cfg.get('overrides', {}).get(screen, {})
        final = []
        for item in result:
            key = 'card%d' % ((item['number'] - 1) % PER_PAGE + 1) if item.get('kind') == 'card' else item['id']
            ov = table.get(key, {})
            for name in ('text', 'x', 'y', 'w', 'h', 'image', 'image_hover'):
                if name in ov and not (name == 'text' and (item.get('kind') in ('card', 'stack', 'note') or item['id'] == 'slot_action')):
                    item[name] = ov[name]
            item['visible'] = ov.get('visible', True)
            if not item['visible']:
                if not everything:
                    continue
                item['enabled'] = False
            final.append(item)
        return final

    def items_raw(self, screen, labels=None, everything=False):
        cfg = self.cfg
        if screen in ('title', 'pause'):
            result = []
            for button in cfg['screens'][screen]:
                visible = button.get('visible', True)
                if visible or everything:
                    result.append(dict(button, enabled=visible))
            return result
        if screen == 'items':
            return self.inventory_items(labels)
        if screen in SETTINGS_SCREENS:
            return self.settings_items(screen, labels or sample_context())
        labels = labels or [dict(number=i + 1, title='%d. Пусто' % (i + 1), sub='', thumb=None, enabled=True, empty=True) for i in range(PER_PAGE)]
        result = []
        for i, d in enumerate(labels[:PER_PAGE]):
            result.append(dict(id='slot:%d' % d['number'], kind='card', number=d['number'], text=d['title'], sub=d['sub'], thumb=d['thumb'], empty=d['empty'], chosen=d.get('chosen', False), x=(0.2, 0.5, 0.8)[i % 3], y=(0.31, 0.69)[i // 3], w=0.29, h=0.35, image='', image_hover='', enabled=d['enabled']))
        for key, text, x, w in (('prev', '<', 0.07, 0.09), ('slot_action', 'Загрузить', 0.27, 0.24), ('delete', 'Удалить', 0.52, 0.22), ('back', 'Назад', 0.76, 0.2), ('next', '>', 0.93, 0.09)):
            result.append(dict(id=key, kind='button', text=text, x=x, y=0.945, w=w, h=0.06, image='', image_hover='', enabled=True))
        return result

    def row(self, kind, key, text, y, w=0.72, h=0.085, **extra):
        return dict(id=key, text=text, x=0.5, y=y, w=w, h=h, image='', image_hover='', enabled=True, kind=kind, **extra)

    def settings_items(self, screen, ctx):
        back = lambda y: self.row('button', 'back', 'Назад', y, 0.3)
        if screen == 'settings':
            from engine import language
            shown = getattr(self, 'language_title', None) or language.title(language.read())
            voice_code = ctx.get('voice_language') or ''
            shown_voice = language.title(voice_code) if voice_code else 'Как в игре'
            return [self.row('button', 'audio', 'Звук…', 0.30, 0.5), self.row('button', 'video', 'Экран…', 0.41, 0.5), self.row('button', 'keys', 'Управление…', 0.52, 0.5), self.row('choice', 'language', 'Язык', 0.63, 0.74, value=shown), self.row('choice', 'voice_language', 'Язык озвучки', 0.74, 0.74, value=shown_voice), back(0.85)]
        if screen == 'audio':
            items = [self.row('slider', 'vol:' + key, text, 0.24 + 0.105 * i, 0.74, value=int(ctx['volumes'][key])) for i, (key, text) in enumerate(VOLUME_ROWS)]
            return items + [back(0.24 + 0.105 * len(items) + 0.03)]
        if screen == 'video':
            items = []
            if ctx.get('res') is not None:
                items.append(self.row('choice', 'res', 'Разрешение', 0.30, 0.74, value=ctx['res']))
            items.append(self.row('choice', 'fullscreen', 'Полный экран', 0.30 + 0.11 * len(items), 0.74, value='Вкл' if ctx['full'] else 'Выкл'))
            if ctx.get('fps') is not None:
                items.append(self.row('choice', 'fps', 'Счётчик кадров', 0.30 + 0.11 * len(items), 0.74, value='Вкл' if ctx['fps'] else 'Выкл'))
            if ctx.get('limit') is not None:
                items.append(self.row('choice', 'fpslimit', 'Лимит кадров', 0.30 + 0.11 * len(items), 0.74, value=ctx['limit']))
            return items + [back(0.30 + 0.11 * len(items) + 0.04)]
        items = []
        for i, (action, name) in enumerate(ACTIONS):
            items.append(self.row('keys', 'key:' + action, name, 0.2 + 0.073 * i, 0.8, 0.07, keys=ctx['keys'][action], slot=ctx.get('slot', 0), capture=(ctx['capture'][1] if ctx.get('capture') and ctx['capture'][0] == action else None)))
        items.append(self.row('button', 'keys_reset', 'Сбросить по умолчанию', 0.2 + 0.1 + 0.073 * len(ACTIONS) + 0.01, 0.4, 0.07))
        items.append(self.row('button', 'back', 'Назад', 0.2 + 0.1 + 0.073 * (len(ACTIONS) + 1) + 0.02, 0.3, 0.07))
        return items

    def parts(self, item, rect):
        l, t, r, b = rect
        width = r - l
        height = b - t
        pad = max(3, height // 6)
        box = max(4, height - 2 * pad)
        if item.get('kind') == 'keys':
            return {'label': (l + pad, t, l + round(width * 0.40), b), 'k1': (l + round(width * 0.42), t + pad, l + round(width * 0.70), b - pad), 'k2': (l + round(width * 0.71), t + pad, r - pad, b - pad)}
        value_w = round(width * 0.14) if item.get('kind') == 'slider' else 0
        minus = (l + round(width * 0.38), t + pad, l + round(width * 0.38) + box, b - pad)
        plus = (r - value_w - pad - box, t + pad, r - value_w - pad, b - pad)
        return {'label': (l + pad, t, l + round(width * 0.38), b), 'minus': minus, 'plus': plus, 'track': (minus[2] + pad, t + pad, plus[0] - pad, b - pad), 'value': (r - value_w, t, r - pad, b)}

    def part_at(self, item, rect, pos):
        x, y = pos
        for name, (l, t, r, b) in self.parts(item, rect).items():
            if name not in ('label', 'value') and l <= x < r and t <= y < b:
                return name
        return 'row'

    def heading(self, screen, slot_mode='load', force=False):
        cfg = self.cfg
        title = cfg['title']
        if screen == 'title':
            source = title
        elif screen == 'pause':
            source = cfg['pause_head']
        else:
            source = dict(text='Предметы' if screen == 'items' else SETTINGS_TITLES[screen] if screen in SETTINGS_SCREENS else ('Загрузка' if slot_mode == 'load' else 'Сохранение'), x=0.5, y=0.1 if screen in SETTINGS_SCREENS else 0.07, size=max(16, round(title['size'] * 0.6)), color=title['color'], visible=True)
            source.update({k: v for k, v in cfg.get('overrides', {}).get(screen, {}).get('heading', {}).items() if k in ('text', 'x', 'y', 'size', 'color', 'visible')})
        if not source.get('visible', True) and not force:
            return None
        return dict(text=source['text'], x=source['x'], y=source['y'], size=source['size'], color=source['color'], visible=source.get('visible', True))

    def visible_labels(self, screen):
        return [item for item in self.cfg['labels'].get(screen, []) if item.get('visible', True)]

    def text_rect(self, text, center, size):
        font = self.font(max(8, size))
        box = ImageDraw.Draw(Image.new('L', (1, 1))).textbbox((0, 0), text, font=font)
        w = box[2] - box[0]
        h = box[3] - box[1]
        return (round(center[0] - w / 2), round(center[1] - h / 2), round(center[0] + w / 2), round(center[1] + h / 2))

    def heading_rect(self, heading, size):
        if not heading:
            return None
        return self.text_rect(heading['text'] or ' ', (heading['x'] * size[0], heading['y'] * size[1]), round(heading['size'] * size[0] / 960))

    def label_rect(self, item, size):
        return self.text_rect(item['text'] or ' ', (item['x'] * size[0], item['y'] * size[1]), round(item['size'] * size[0] / 960))

    def rects(self, items, size):
        w, h = size
        result = []
        for item in items:
            cx = item['x'] * w
            cy = item['y'] * h
            bw = item['w'] * w
            bh = item['h'] * h
            result.append((round(cx - bw / 2), round(cy - bh / 2), round(cx + bw / 2), round(cy + bh / 2)))
        return result

    def hit(self, items, pos, size):
        x, y = pos
        for index, (l, t, r, b) in enumerate(self.rects(items, size)):
            if l <= x < r and t <= y < b:
                return index
        return None

    def backdrop(self, size):
        bg = self.cfg['background']
        key = (bg.get('file'), bg.get('fit'), bg.get('color'), tuple(size))
        if self.back_cache is not None and self.back_cache[0] == key:
            return self.back_cache[1].copy()
        self.back_cache = (key, self.make_backdrop(size, bg))
        return self.back_cache[1].copy()

    def make_backdrop(self, size, bg):
        out = Image.new('RGBA', size, rgb(bg['color']) + (255,))
        picture = self.image(bg.get('file'))
        if picture is None:
            return out
        w, h = size
        fit = bg.get('fit', 'auto')
        if fit == 'auto':
            ratio = (picture.width / picture.height) / (w / h)
            fit = 'cover' if abs(ratio - 1.0) <= 0.15 else 'fit'
        if fit == 'stretch':
            out.alpha_composite(picture.resize(size, Image.Resampling.LANCZOS))
        elif fit == 'cover':
            out.alpha_composite(ImageOps.fit(picture, size, Image.Resampling.LANCZOS))
        else:
            ratio = min(w / picture.width, h / picture.height)
            scaled = picture.resize((max(1, round(picture.width * ratio)), max(1, round(picture.height * ratio))), Image.Resampling.LANCZOS)
            out.alpha_composite(scaled, ((w - scaled.width) // 2, (h - scaled.height) // 2))
        return out

    def put(self, draw, xy, text, font, color, style):
        st = self.cfg.get(style + '_style', {})
        scale = getattr(self, 'scale', 1.0)
        out = round(st.get('outline', 0) * scale)
        if st.get('outline', 0) > 0:
            out = max(1, out)
        sh = round(st.get('shadow', 0) * scale)
        layer = getattr(self, 'layer', None)
        if sh > 0 and layer is not None:
            blur = round(st.get('shadow_blur', 0) * scale)
            x, y = xy
            box = draw.textbbox((x, y), text, font=font, stroke_width=out)
            m = blur * 3 + out + 2
            region = (box[0] - m, box[1] - m, box[2] + m + sh, box[3] + m + sh)
            small = Image.new('RGBA', (max(1, region[2] - region[0]), max(1, region[3] - region[1])), (0, 0, 0, 0))
            color_s = rgb(st.get('shadow_color', '#000000')) + (round(255 * st.get('shadow_opacity', 0.6)),)
            ImageDraw.Draw(small).text((x - region[0] + sh, y - region[1] + sh), text, font=font, fill=color_s, stroke_width=out, stroke_fill=color_s)
            if blur > 0:
                small = small.filter(ImageFilter.GaussianBlur(blur))
            composite(layer, small, region[0], region[1])
        if out:
            draw.text(xy, text, font=font, fill=color, stroke_width=out, stroke_fill=rgb(st.get('outline_color', '#000000')) + (255,))
        else:
            draw.text(xy, text, font=font, fill=color)

    def text_at(self, draw, text, center, size, color, scale_limit=None, style='text'):
        font = self.font(size)
        while scale_limit and size > 8:
            box = draw.textbbox((0, 0), text, font=font)
            if box[2] - box[0] <= scale_limit:
                break
            size -= 1
            font = self.font(size)
        box = draw.textbbox((0, 0), text, font=font)
        x = center[0] - (box[2] - box[0]) / 2 - box[0]
        y = center[1] - (box[3] - box[1]) / 2 - box[1]
        self.put(draw, (round(x), round(y)), text, font, color, style)

    def left_text(self, draw, text, rect, size, color, align='left', limit=None, style='text'):
        l, t, r, b = rect
        font = self.font(size)
        while size > 8:
            box = draw.textbbox((0, 0), text, font=font)
            if box[2] - box[0] <= (limit or (r - l)):
                break
            size -= 1
            font = self.font(size)
        box = draw.textbbox((0, 0), text, font=font)
        y = (t + b) / 2 - (box[3] - box[1]) / 2 - box[1]
        x = l - box[0] if align == 'left' else (l + r) / 2 - (box[2] - box[0]) / 2 - box[0] if align == 'center' else r - (box[2] - box[0]) - box[0]
        self.put(draw, (round(x), round(y)), text, font, color, style)

    def draw_row(self, layer, draw, item, rect, selected, scale):
        cfg = self.cfg
        colors = cfg['colors']
        style = cfg['button_style']
        l, t, r, b = rect
        radius = round(style['radius'] * scale)
        border = max(1, round(style['border'] * scale)) if style['border'] > 0 else 0
        alpha = round(255 * style['opacity'])
        fill = colors['button_hover'] if selected else colors['button']
        draw.rounded_rectangle((l, t, r - 1, b - 1), radius=radius, fill=rgb(fill) + (alpha,), outline=rgb(colors['border']) + (255,) if border else None, width=max(1, border))
        text_color = rgb(colors['text_hover'] if selected else colors['text']) + (255,)
        small = rgb(colors['text']) + (255,)
        size = max(8, min(round(cfg['font_size'] * scale), round((b - t) * 0.52)))
        parts = self.parts(item, rect)
        inner = max(3, round(6 * scale))

        def cell(box, fill_color, text, color, outline=None, width=1):
            draw.rounded_rectangle((box[0], box[1], box[2] - 1, box[3] - 1), radius=max(2, radius // 2), fill=rgb(fill_color) + (255,), outline=rgb(outline or colors['border']) + (255,), width=width)
            self.left_text(draw, text, box, size, color, 'center', (box[2] - box[0]) - 6)
        self.left_text(draw, item['text'], parts['label'], size, text_color, 'left')
        kind = item['kind']
        if kind == 'keys':
            for slot, name in enumerate(('k1', 'k2')):
                active = selected and item.get('slot', 0) == slot
                capturing = item.get('capture') == slot
                text = 'нажмите клавишу…' if capturing else item['keys'][slot]
                cell(parts[name], colors['button_hover'] if active else colors['button'], text, rgb(colors['text_hover'] if active else colors['text']) + (255,), colors['button_hover'] if active else None, max(2, border))
            return
        cell(parts['minus'], colors['button'], '-', small)
        cell(parts['plus'], colors['button'], '+', small)
        tl, tt, tr, tb = parts['track']
        if kind == 'slider':
            value = max(0, min(100, item['value']))
            mid = (tt + tb) // 2
            thick = max(3, round(5 * scale))
            draw.rounded_rectangle((tl, mid - thick // 2, tr, mid + thick // 2), radius=thick // 2, fill=rgb(colors['border']) + (255,))
            x = tl + round((tr - tl) * value / 100)
            if x > tl:
                draw.rounded_rectangle((tl, mid - thick // 2, x, mid + thick // 2), radius=thick // 2, fill=rgb(colors['text_hover'] if selected else colors['button_hover']) + (255,))
            knob = max(6, (tb - tt) // 2)
            draw.ellipse((x - knob // 2, mid - knob // 2, x + knob // 2, mid + knob // 2), fill=rgb(colors['text']) + (255,), outline=rgb(colors['border']) + (255,))
            self.left_text(draw, '%d%%' % value, parts['value'], size, text_color, 'center')
        else:
            self.left_text(draw, str(item['value']), parts['track'], size, text_color, 'center')

    def inventory_items(self, data):
        result = []
        for i, row in enumerate(data['rows']):
            result.append(dict(id='row%d' % (i + 1), key_id=row['id'], kind='stack', text=row['name'], count=row['count'], icon=row['icon'], key=row['kind'] == 'key', chosen=row['chosen'], x=0.30, y=0.19 + 0.1 * i, w=0.48, h=0.088, image='', image_hover='', enabled=True))
        if data['total'] > data['shown']:
            result.append(dict(id='scrollbar', kind='note', bar=(data['top'], data['total'], data['shown']), text='', body='', x=0.565, y=0.49, w=0.014, h=0.688, image='', image_hover='', enabled=False))
        desc = data.get('desc')
        result.append(dict(id='desc', kind='note', text=desc['name'] if desc else 'Пусто', body=desc['text'] if desc else 'В инвентаре пока ничего нет.', extra=desc.get('extra', '') if desc else '', icon=desc.get('icon', '') if desc else '', scroll=desc.get('scroll', 0) if desc else 0, x=0.78, y=0.49, w=0.38, h=0.688, image='', image_hover='', enabled=False))
        for key, text, x, w, enabled in (('use', 'Использовать', 0.22, 0.28, bool(data['rows'])), ('back', 'Назад', 0.52, 0.22, True)):
            result.append(dict(id=key, kind='button', text=text, x=x, y=0.94, w=w, h=0.06, image='', image_hover='', enabled=enabled))
        return result

    def wrap(self, draw, text, font, width):
        lines = []
        for paragraph in str(text).replace('\r\n', '\n').split('\n'):
            line = ''
            for word in paragraph.split():
                test = line + ' ' + word if line else word
                if draw.textlength(test, font=font) <= width:
                    line = test
                else:
                    if line:
                        lines.append(line)
                    line = word
            lines.append(line)
        return lines

    def draw_stack(self, layer, draw, item, rect, selected, scale):
        cfg = self.cfg
        colors = cfg['colors']
        style = cfg['button_style']
        l, t, r, b = rect
        radius = round(style['radius'] * scale)
        border = max(1, round(style['border'] * scale)) if style['border'] > 0 else 0
        chosen = bool(item.get('chosen'))
        hot = selected or chosen
        fill = colors['button_hover'] if chosen else colors['button']
        draw.rounded_rectangle((l, t, r - 1, b - 1), radius=radius, fill=rgb(fill) + (round(255 * style['opacity']),), outline=rgb(colors['text_hover'] if chosen else colors['button_hover'] if selected else colors['border']) + (255,), width=max(3, border + 1) if hot else max(1, border))
        pad = max(3, round(6 * scale))
        side = max(8, (b - t) - 2 * pad)
        box = (l + pad, t + pad, l + pad + side, t + pad + side)
        picture = self.image(item['icon']) if item.get('icon') else None
        if picture is not None:
            composite(layer, ImageOps.fit(picture, (side, side), Image.Resampling.LANCZOS), box[0], box[1])
        else:
            draw.rounded_rectangle((box[0], box[1], box[2] - 1, box[3] - 1), radius=max(2, radius // 2), fill=(22, 26, 34, 255), outline=rgb(colors['border']) + (255,))
        size = max(8, min(round(cfg['font_size'] * scale), round((b - t) * 0.5)))
        color = rgb(colors['text_hover'] if chosen else colors['text']) + (255,)
        count_w = round((r - l) * 0.16)
        name = item['text'] + (' ★' if item.get('key') else '')
        self.left_text(draw, name, (box[2] + pad, t, r - count_w - pad, b), size, color, 'left')
        self.left_text(draw, '\u00d7%d' % item['count'], (r - count_w - pad, t, r - pad, b), size, color, 'right')

    def draw_note(self, layer, draw, item, rect, selected, scale):
        cfg = self.cfg
        colors = cfg['colors']
        style = cfg['button_style']
        l, t, r, b = rect
        radius = round(style['radius'] * scale)
        border = max(1, round(style['border'] * scale)) if style['border'] > 0 else 0
        text_color = rgb(colors['text']) + (255,)
        if item.get('bar'):
            top, total, shown = item['bar']
            round_r = max(2, (r - l) // 2)
            draw.rounded_rectangle((l, t, r - 1, b - 1), radius=round_r, fill=rgb(colors['border']) + (120,))
            span = b - t
            thumb = max(12, round(span * shown / total))
            thumb_top = t + round((span - thumb) * (top / max(1, total - shown)))
            draw.rounded_rectangle((l, thumb_top, r - 1, thumb_top + thumb - 1), radius=round_r, fill=rgb(colors['text']) + (255,))
            return
        if item.get('compact'):
            size = max(8, round(cfg['font_size'] * scale * 0.62))
            self.left_text(draw, item['text'], rect, size, rgb(colors['disabled']) + (255,), 'center')
            return
        draw.rounded_rectangle((l, t, r - 1, b - 1), radius=radius, fill=rgb(colors['button']) + (round(255 * style['opacity']),), outline=rgb(colors['border']) + (255,) if border else None, width=max(1, border))
        pad = max(4, round(10 * scale))
        title_size = max(8, round(cfg['font_size'] * scale * 1.05))
        title_h = round(title_size * 1.5)
        side = round(min((r - l) * 0.5, (b - t) * 0.38))
        bx = (l + r - side) // 2
        draw.rounded_rectangle((bx - pad // 2, t + pad // 2, bx + side + pad // 2, t + pad + side + pad // 2), radius=max(2, radius // 2), fill=(22, 26, 34, 255), outline=rgb(colors['border']) + (255,))
        picture = self.image(item.get('icon')) if item.get('icon') else None
        if picture is not None:
            composite(layer, ImageOps.fit(picture, (side, side), Image.Resampling.LANCZOS), bx, t + pad)
        off = side + pad
        self.left_text(draw, item['text'], (l + pad, t + pad + off, r - pad, t + pad + off + title_h), title_size, text_color, 'left')
        y = t + pad * 2 + title_h + off
        room = b - pad - y
        width = r - l - 2 * pad
        body_size = max(8, round(cfg['font_size'] * scale * 0.75))
        floor_size = max(8, round(body_size * 0.8))
        while True:
            font = self.font(body_size)
            line_h = round(body_size * 1.3)
            body_lines = self.wrap(draw, item.get('body', ''), font, width)
            extra_lines = self.wrap(draw, item['extra'], font, width) if item.get('extra') else []
            total = len(body_lines) + (len(extra_lines) + 1 if extra_lines else 0)
            if total * line_h <= room or body_size <= floor_size:
                break
            body_size -= 1
        fit = max(1, room // line_h)
        tail = len(extra_lines) + 1 if extra_lines else 0
        allowed = max(1, fit - tail)
        longest = max(0, len(body_lines) - allowed)
        self.desc_max = longest
        start = max(0, min(int(item.get('scroll', 0)), longest))
        lines = body_lines[start:start + allowed]
        lines += [''] * (allowed - len(lines))
        lines += [''] + extra_lines if extra_lines else []
        for line in lines[:fit]:
            if line:
                self.put(draw, (l + pad, y), line, font, text_color, 'text')
            y += line_h
        if longest:
            mark = max(4, round(5 * scale))
            cx = r - pad - mark
            if start > 0:
                top_y = t + pad * 2 + title_h + off + mark
                draw.polygon([(cx, top_y - mark), (cx - mark, top_y + mark), (cx + mark, top_y + mark)], fill=rgb(colors['text']) + (255,))
            if start < longest:
                bottom_y = t + pad * 2 + title_h + off + allowed * line_h - mark
                draw.polygon([(cx, bottom_y + mark), (cx - mark, bottom_y - mark), (cx + mark, bottom_y - mark)], fill=rgb(colors['text']) + (255,))

    def draw_card(self, layer, draw, item, rect, selected, scale):
        cfg = self.cfg
        colors = cfg['colors']
        style = cfg['button_style']
        l, t, r, b = rect
        radius = round(style['radius'] * scale)
        border = max(1, round(style['border'] * scale)) if style['border'] > 0 else 0
        enabled = item.get('enabled', True)
        marked = bool(item.get('chosen'))
        fill = colors['button_hover'] if marked and enabled else colors['button']
        outline = colors['button_hover'] if marked else colors['border']
        draw.rounded_rectangle((l, t, r - 1, b - 1), radius=radius, fill=rgb(fill) + (round(255 * style['opacity']),), outline=rgb(outline) + (255,), width=max(3, border + 1) if marked else max(1, border))
        pad = max(4, round(8 * scale))
        size = max(8, round(cfg['font_size'] * scale * 0.62))
        line = round(size * 1.35)
        tw = r - l - 2 * pad
        try:
            out_w, out_h = self.project['output_size']
        except Exception:
            out_w, out_h = 16, 9
        th = min(round(tw * out_h / out_w), (b - t) - 3 * pad - 2 * line)
        box = (l + pad, t + pad, r - pad, t + pad + max(4, th))
        pic = self.thumb(item['thumb']) if item.get('thumb') else None
        if pic is not None:
            composite(layer, ImageOps.fit(pic, (box[2] - box[0], box[3] - box[1]), Image.Resampling.LANCZOS).convert('RGBA'), box[0], box[1])
        else:
            draw.rounded_rectangle((box[0], box[1], box[2] - 1, box[3] - 1), radius=max(2, radius // 2), fill=(22, 26, 34, 255), outline=rgb(colors['border']) + (255,))
            from engine import language as game_language
            self.left_text(draw, game_language.word(self.project, 'Пусто' if item.get('empty') else 'Нет превью'), box, size, rgb(colors['disabled']) + (255,), 'center')
        color = rgb(colors['disabled'] if not enabled else (colors['text_hover'] if marked else colors['text'])) + (255,)
        y = box[3] + pad
        self.left_text(draw, item['text'], (l + pad, y, r - pad, y + line), size, color, 'left')
        if item.get('sub'):
            self.left_text(draw, item['sub'], (l + pad, y + line, r - pad, y + 2 * line), max(8, round(size * 0.9)), color, 'left')

    def render(self, items, index, size, opaque=True, heading=None, notice='', backdrop=True, labels=None):
        cfg = self.cfg
        from engine import language as game_language
        items, heading, notice, labels = game_language.localize(self, items, heading, notice, labels)
        w, h = size
        scale = w / 960
        colors = cfg['colors']
        style = cfg['button_style']
        if opaque and backdrop:
            out = self.backdrop(size)
        elif opaque:
            out = Image.new('RGBA', size, (0, 0, 0, 0))
        else:
            out = Image.new('RGBA', size, (0, 0, 0, round(255 * cfg['pause_dim'])))
        layer = Image.new('RGBA', size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        self.layer = layer
        self.scale = scale
        if heading and heading.get('text'):
            self.text_at(draw, heading['text'], (heading['x'] * w, heading['y'] * h), max(8, round(heading['size'] * scale)), rgb(heading['color']) + (255,), style='title')
        for item in labels or []:
            self.text_at(draw, item['text'], (item['x'] * w, item['y'] * h), max(8, round(item['size'] * scale)), rgb(item['color']) + (255,), style='text')
        radius = round(style['radius'] * scale)
        border = round(style['border'] * scale)
        if style['border'] > 0:
            border = max(1, border)
        alpha = round(255 * style['opacity'])
        for i, (item, rect) in enumerate(zip(items, self.rects(items, size))):
            selected = i == index
            enabled = item.get('enabled', True)
            l, t, r, b = rect
            if r <= l or b <= t:
                continue
            if item.get('kind') in ('slider', 'choice', 'keys'):
                self.draw_row(layer, draw, item, rect, selected, scale)
                continue
            if item.get('kind') == 'stack':
                self.draw_stack(layer, draw, item, rect, selected, scale)
                continue
            if item.get('kind') == 'note':
                self.draw_note(layer, draw, item, rect, selected, scale)
                continue
            if item.get('kind') == 'card':
                self.draw_card(layer, draw, item, rect, selected, scale)
                continue
            file = item.get('image_hover') if selected and item.get('image_hover') else item.get('image')
            picture = self.image(file)
            if picture is not None:
                fitted = ImageOps.fit(picture, (r - l, b - t), Image.Resampling.LANCZOS)
                if not enabled:
                    fitted.putalpha(fitted.getchannel('A').point(lambda v: v // 2))
                composite(layer, fitted, l, t)
                if selected and not item.get('image_hover'):
                    draw.rounded_rectangle((l, t, r - 1, b - 1), radius=radius, outline=rgb(colors['button_hover']) + (255,), width=max(2, border))
            else:
                fill = colors['button_hover'] if selected and enabled else colors['button']
                draw.rounded_rectangle((l, t, r - 1, b - 1), radius=radius, fill=rgb(fill) + (alpha,), outline=rgb(colors['border']) + (255,) if border else None, width=max(1, border))
            if not enabled:
                color = rgb(colors['disabled'])
            elif selected and picture is None:
                color = rgb(colors['text_hover'])
            else:
                color = rgb(colors['text'])
            self.text_at(draw, item['text'], ((l + r) / 2, (t + b) / 2), max(8, round(cfg['font_size'] * scale)), color + (255,), scale_limit=(r - l) - round(20 * scale))
        if notice:
            self.text_at(draw, notice, (w / 2, h * (0.888 if any(i.get('kind') == 'card' for i in items) else 0.95)), max(8, round(cfg['font_size'] * 0.6 * scale)), rgb(colors['text']) + (255,))
        out.alpha_composite(layer)
        return out

    def cursor(self, size):
        cfg = self.cfg['cursor']
        picture = self.image(cfg.get('file'))
        if picture is None:
            return None
        k = (size[0] / 960) * cfg.get('scale', 1.0)
        key = ('cursor', cfg.get('file'), round(k, 3))
        if key not in self.images:
            self.images[key] = picture.resize((max(1, round(picture.width * k)), max(1, round(picture.height * k))), Image.Resampling.LANCZOS)
        hot = cfg.get('hotspot', [0, 0])
        return self.images[key], (round(hot[0] * k), round(hot[1] * k))
