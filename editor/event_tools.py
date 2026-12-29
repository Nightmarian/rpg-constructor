import copy
import re
import uuid
from engine.areas import size, shift, bounds
from support.i18n import _

SUFFIX = _(' (копия)')
MAX_SIDE = 64

def inside(m, x, y):
    return 0 <= x < m['width'] and 0 <= y < m['height']

def rect_free(m, x, y, w, h, ignore=None):
    if w < 1 or h < 1 or x < 0 or y < 0 or (x + w > m['width']) or (y + h > m['height']):
        return False
    for e in m['events']:
        if e is ignore:
            continue
        ex, ey, ew, eh = bounds(e)
        if ex < x + w and x < ex + ew and (ey < y + h) and (y < ey + eh):
            return False
    return True

def occupied(m, x, y, ignore=None):
    for e in m['events']:
        if e is ignore:
            continue
        ex, ey, ew, eh = bounds(e)
        if ex <= x < ex + ew and ey <= y < ey + eh:
            return True
    return False

def move(m, event, x, y):
    w, h = size(event)
    ox, oy = shift(event)
    left = x - ox
    top = y - oy
    if left < 0 or top < 0 or (left + w > m['width']) or (top + h > m['height']):
        raise ValueError(_('Клетка за пределами карты'))
    if not rect_free(m, left, top, w, h, event):
        raise ValueError(_('Клетка занята другим событием'))
    event['x'] = x
    event['y'] = y

def reshape(m, event, x, y, w, h):
    if any((type(v) is not int for v in (x, y, w, h))) or w < 1 or h < 1 or (w > MAX_SIDE) or (h > MAX_SIDE):
        raise ValueError(_('Размер — целые числа от 1 до {0}').format(str(MAX_SIDE)))
    if x < 0 or y < 0 or x + w > m['width'] or (y + h > m['height']):
        raise ValueError(_('Событие выходит за пределы карты'))
    ax = event['x']
    ay = event['y']
    if not (x <= ax < x + w and y <= ay < y + h):
        raise ValueError(_('Клетка с картинкой должна остаться внутри области'))
    if not rect_free(m, x, y, w, h, event):
        raise ValueError(_('Область пересекается с другим событием'))
    ox = ax - x
    oy = ay - y
    if (w, h) == (1, 1):
        event.pop('w', None)
        event.pop('h', None)
    else:
        event['w'] = w
        event['h'] = h
    for key, value in (('ox', ox), ('oy', oy)):
        if value:
            event[key] = value
        else:
            event.pop(key, None)
    frame = event.get('grow')
    if frame and (w + frame[0] + frame[2] < 0.1 or h + frame[1] + frame[3] < 0.1):
        event.pop('grow', None)

def resize(m, event, w, h):
    ox, oy = shift(event)
    left = event['x'] - ox if ox < w else event['x']
    top = event['y'] - oy if oy < h else event['y']
    reshape(m, event, left, top, w, h)

def parse_size(text):
    parts = [p for p in re.split('[xх×*,;:\\s]+', text.strip().lower()) if p]
    if len(parts) != 2 or not all((p.isdecimal() for p in parts)):
        raise ValueError(_('Введите ширину и высоту, например 3x2'))
    return (int(parts[0]), int(parts[1]))

def copy_event(event):
    new = copy.deepcopy(event)
    new['id'] = 'event_' + uuid.uuid4().hex[:10]
    name = event.get('name')
    if name and (not name.endswith(SUFFIX)):
        new['name'] = name + SUFFIX
    return new

def nearest_free(m, x, y, w=1, h=1):
    x = min(max(x, 0), max(0, m['width'] - w))
    y = min(max(y, 0), max(0, m['height'] - h))
    for r in range(max(m['width'], m['height']) + 1):
        ring = [(x + dx, y + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if max(abs(dx), abs(dy)) == r]
        ring.sort(key=lambda c: (abs(c[0] - x) + abs(c[1] - y), c[1], c[0]))
        for cx, cy in ring:
            if rect_free(m, cx, cy, w, h):
                return (cx, cy)
    return None

def paste(m, clip, x, y):
    w, h = size(clip)
    ox, oy = shift(clip)
    cell = nearest_free(m, x, y, w, h)
    if cell is None:
        raise ValueError(_('На карте нет свободных клеток'))
    new = copy_event(clip)
    new['x'] = cell[0] + ox
    new['y'] = cell[1] + oy
    m['events'].append(new)
    return new

def duplicate(m, event):
    left, top, w, h = bounds(event)
    return paste(m, event, left + w, top)
