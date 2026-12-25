import os
from PIL import Image, ImageEnhance, ImageFilter

MODES = ('outline', 'bright', 'both', 'none')
ALPHA_HIT = 16
_images = {}
_derived = {}


def load(path):
    if not path:
        return None
    try:
        stamp = os.path.getmtime(path)
    except OSError:
        return None
    key = (path, stamp)
    img = _images.get(key)
    if img is None:
        try:
            with Image.open(path) as src:
                img = src.convert('RGBA')
        except Exception:
            return None
        if len(_images) > 64:
            _images.clear()
            _derived.clear()
        _images[key] = img
    return img


def hidden_key(event_key, index):
    return 'hs:%s:%d' % (event_key, index)


def geometry(bg, size):
    w, h = size
    f = min(w / bg.width, h / bg.height)
    pw = max(1, round(bg.width * f))
    ph = max(1, round(bg.height * f))
    return f, (w - pw) // 2, (h - ph) // 2, pw, ph


def layer_box(layer, img, f, ox, oy):
    s = float(layer.get('scale', 1.0))
    return (ox + round(layer.get('x', 0) * f), oy + round(layer.get('y', 0) * f),
            max(1, round(img.width * s * f)), max(1, round(img.height * s * f)))


def visible(cmd, flags, self_flags, key):
    from project.schema import condition_ok
    result = []
    for i, layer in enumerate(cmd.get('layers', [])):
        if flags.get(hidden_key(key, i)):
            continue
        if condition_ok(layer.get('condition', {}), flags, self_flags, key):
            result.append(i)
    return result


def pick(layers, indexes, pos, f, ox, oy):
    px, py = pos
    for i in reversed(list(indexes)):
        layer = layers[i]
        img = load(layer.get('file'))
        if img is None:
            continue
        x, y, w, h = layer_box(layer, img, f, ox, oy)
        if not (x <= px < x + w and y <= py < y + h):
            continue
        ix = min(img.width - 1, int((px - x) * img.width / w))
        iy = min(img.height - 1, int((py - y) * img.height / h))
        if img.getpixel((ix, iy))[3] >= ALPHA_HIT:
            return i
    return None


def brighten(img):
    rgb = ImageEnhance.Brightness(img.convert('RGB')).enhance(1.3)
    out = rgb.convert('RGBA')
    out.putalpha(img.getchannel('A'))
    return out


def outline(img, width, color=(255, 235, 120, 255)):
    width = max(1, min(10, int(width)))
    size = (img.width + 2 * width, img.height + 2 * width)
    alpha = Image.new('L', size, 0)
    alpha.paste(img.getchannel('A'), (width, width))
    grown = alpha.filter(ImageFilter.MaxFilter(2 * width + 1))
    ring = Image.new('RGBA', size, color)
    ring.putalpha(grown)
    ring.alpha_composite(img, (width, width))
    return ring, width


def highlighted(img, mode, width):
    key = (id(img), mode, int(width))
    hit = _derived.get(key)
    if hit is not None and hit[0] is img:
        return hit[1]
    base, pad = img, 0
    if mode in ('bright', 'both'):
        base = brighten(base)
    if mode in ('outline', 'both'):
        base, pad = outline(base, width)
    if len(_derived) > 200:
        _derived.clear()
    _derived[key] = (img, (base, pad))
    return base, pad


def check(c, check_condition, run, depth):
    if not c.get('background'):
        raise ValueError('Missing scene background')
    layers = c.get('layers')
    if type(layers) is not list or not 1 <= len(layers) <= 60:
        raise ValueError('Invalid scene layers')
    for layer in layers:
        if not isinstance(layer, dict) or not layer.get('file'):
            raise ValueError('Missing layer file')
        for key in ('x', 'y'):
            if type(layer.get(key, 0)) not in (int, float):
                raise ValueError('Invalid layer position')
        scale = layer.get('scale', 1.0)
        if type(scale) not in (int, float) or not 0.05 <= scale <= 20:
            raise ValueError('Invalid layer scale')
        if layer.get('highlight', 'outline') not in MODES:
            raise ValueError('Invalid layer highlight')
        check_condition(layer.get('condition', {}))
        inner = layer.get('commands', [])
        if type(inner) is not list:
            raise ValueError('Invalid layer commands')
        run(inner, depth + 1)
