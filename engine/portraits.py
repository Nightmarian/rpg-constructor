import math
import os
import re
from functools import lru_cache
from PIL import Image, ImageEnhance, ImageOps
from engine.faces import walk

SPRITE_FILTERS = dict(brightness=1.0, contrast=1.0, saturation=1.0, opacity=1.0, tint='#ffffff', tint_strength=0.0, mode='none')
DIM_DEFAULT = dict(brightness=0.45, saturation=0.8, scale=0.92)
MODES = ('none', 'gray', 'sepia')
RANGES = dict(brightness=(0.0, 2.0), contrast=(0.0, 2.0), saturation=(0.0, 2.0), opacity=(0.0, 1.0), tint_strength=(0.0, 1.0))
PRESETS = {'gray': dict(mode='gray'), 'sepia': dict(mode='sepia'), 'dark': dict(brightness=0.5), 'red': dict(tint='#ff2020', tint_strength=0.35), 'blue': dict(tint='#4060ff', tint_strength=0.3), 'ghost': dict(opacity=0.5, saturation=0.4)}
COLOR = re.compile('^#[0-9a-fA-F]{6}$')
_cache = {}

def number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high

def check_filters(f):
    if type(f) is not dict:
        raise ValueError('Invalid portrait filters')
    for key, value in f.items():
        if key in RANGES:
            if not number(value, *RANGES[key]):
                raise ValueError('Invalid portrait filter: ' + key)
        elif key == 'tint':
            if type(value) is not str or not COLOR.match(value):
                raise ValueError('Invalid portrait tint')
        elif key == 'mode':
            if value not in MODES:
                raise ValueError('Invalid portrait filter mode')
        else:
            raise ValueError('Unknown portrait filter: ' + str(key))

def check_layout(s):
    if 'x' in s and not number(s['x'], -0.5, 1.5):
        raise ValueError('Invalid portrait x')
    if 'y' in s and not number(s['y'], 0.0, 1.5):
        raise ValueError('Invalid portrait y')
    if 'scale' in s and not number(s['scale'], 0.1, 2.0):
        raise ValueError('Invalid portrait scale')
    if 'flip' in s and type(s['flip']) is not bool:
        raise ValueError('Invalid portrait flip')
    if 'crop' in s:
        c = s['crop']
        if type(c) is not list or len(c) != 4 or not all((number(v, 0.0, 1.0) for v in c)) or c[0] >= c[2] or c[1] >= c[3]:
            raise ValueError('Invalid portrait crop')
    if 'filters' in s:
        check_filters(s['filters'])

def check_dim(dim):
    if type(dim) is not dict:
        raise ValueError('Invalid portrait dim')
    rest = dict(dim)
    if 'scale' in rest and not number(rest.pop('scale'), 0.5, 1.0):
        raise ValueError('Invalid portrait dim scale')
    check_filters(rest)

def check(portraits, dim=None):
    if type(portraits) is not dict:
        raise ValueError('Invalid portraits')
    for cid, char in portraits.items():
        if type(cid) is not str or not cid or type(char) is not dict:
            raise ValueError('Invalid portrait character')
        if type(char.get('name')) is not str or not char['name'].strip():
            raise ValueError('Invalid portrait character name')
        poses = char.get('poses')
        if type(poses) is not list:
            raise ValueError('Invalid portrait sprites')
        seen = set()
        for s in poses:
            if type(s) is not dict or type(s.get('id')) is not str or not s['id'] or s['id'] in seen:
                raise ValueError('Invalid portrait sprite id')
            seen.add(s['id'])
            if type(s.get('name')) is not str or not s['name'].strip():
                raise ValueError('Invalid portrait sprite name')
            if type(s.get('file')) is not str or not s['file']:
                raise ValueError('Missing portrait sprite file')
            check_layout(s)
    if dim is not None:
        check_dim(dim)

def check_ref(p, ref):
    char = (p.get('portraits') or {}).get(ref.get('id') if type(ref) is dict else None)
    if char is None:
        raise ValueError('Missing portrait character')

def find(p, ref):
    if type(ref) is not dict:
        return None
    char = (p.get('portraits') or {}).get(ref.get('id'))
    if char is None or not char.get('poses'):
        return None
    return next((s for s in char['poses'] if s['id'] == ref.get('pose')), char['poses'][0])

def source(pose, preset=None):
    filters = dict(SPRITE_FILTERS)
    filters.update(pose.get('filters') or {})
    filters.update(PRESETS.get(preset) or {})
    crop = pose.get('crop') or (0.0, 0.0, 1.0, 1.0)
    return dict(file=pose['file'], crop=[float(v) for v in crop], x=float(pose.get('x', 0.5)), y=float(pose.get('y', 1.0)), scale=float(pose.get('scale', 0.8)), flip=bool(pose.get('flip', False)), filters=filters)

def resolve(p, ref, preset=None):
    pose = find(p, ref)
    return source(pose, preset) if pose else None

def commands_of(p):
    for m in p['maps'].values():
        for e in m['events']:
            for pg in e['pages']:
                yield from walk(pg['commands'])

def count_uses(p, char, pose=None):
    total = 0
    for c in commands_of(p):
        ref = c.get('portrait')
        if isinstance(ref, dict) and ref.get('id') == char and (pose is None or ref.get('pose') == pose):
            total += 1
        elif pose is None and (c.get('speaker') == char or c.get('char') == char):
            total += 1
        for m in c.get('cast') or []:
            if isinstance(m, dict) and m.get('char') == char and (pose is None or m.get('pose') == pose):
                total += 1
    return total

@lru_cache(maxsize=32)
def _load(file, stamp):
    return Image.open(file).convert('RGBA')

def apply_filters(img, f):
    f = dict(SPRITE_FILTERS, **f)
    alpha = img.getchannel('A')
    rgb = img.convert('RGB')
    if f['mode'] == 'gray':
        rgb = ImageOps.grayscale(rgb).convert('RGB')
    elif f['mode'] == 'sepia':
        rgb = ImageOps.colorize(ImageOps.grayscale(rgb), '#2b1a0a', '#f4dfb5')
    if f['saturation'] != 1.0:
        rgb = ImageEnhance.Color(rgb).enhance(f['saturation'])
    if f['contrast'] != 1.0:
        rgb = ImageEnhance.Contrast(rgb).enhance(f['contrast'])
    if f['brightness'] != 1.0:
        rgb = ImageEnhance.Brightness(rgb).enhance(f['brightness'])
    if f['tint_strength'] > 0:
        rgb = Image.blend(rgb, Image.new('RGB', rgb.size, f['tint']), f['tint_strength'])
    if f['opacity'] < 1.0:
        alpha = alpha.point([round(v * f['opacity']) for v in range(256)])
    out = rgb.copy()
    out.putalpha(alpha)
    return out

def render(src, size, dim=None):
    w, h = size
    if dim:
        dim = dict(DIM_DEFAULT, **dim)
    key = (src['file'], tuple(src['crop']), src['flip'], tuple(sorted(src['filters'].items())), src['scale'], tuple(size), tuple(sorted(dim.items())) if dim else None)
    pic = _cache.get(key)
    if pic is None:
        try:
            raw = _load(src['file'], os.path.getmtime(src['file']))
            l, t, r, b = src['crop']
            x0 = round(l * raw.width)
            y0 = round(t * raw.height)
            img = raw.crop((x0, y0, max(x0 + 1, round(r * raw.width)), max(y0 + 1, round(b * raw.height))))
            if src['flip']:
                img = ImageOps.mirror(img)
            height = max(1, round(h * src['scale'] * (dim['scale'] if dim else 1.0)))
            width = max(1, round(img.width * height / img.height))
            img = img.resize((width, height), Image.Resampling.LANCZOS)
            img = apply_filters(img, src['filters'])
            if dim:
                img = apply_filters(img, dict((k, v) for k, v in dim.items() if k != 'scale'))
            pic = img
        except Exception:
            pic = False
        if len(_cache) > 64:
            _cache.clear()
        _cache[key] = pic
    if not pic:
        return None
    return pic, round(src['x'] * w - pic.width / 2), round(src['y'] * h - pic.height)
