import copy
import re
import uuid
from engine.areas import size

SUFFIX = ' (копия)'
MAX_SIDE = 64

def inside(m, x, y):
    return 0 <= x < m['width'] and 0 <= y < m['height']

def rect_free(m, x, y, w, h, ignore=None):
    if w < 1 or h < 1 or x < 0 or y < 0 or (x + w > m['width']) or (y + h > m['height']):
        return False
    for e in m['events']:
        if e is ignore:
            continue
        ew, eh = size(e)
        if e['x'] < x + w and x < e['x'] + ew and (e['y'] < y + h) and (y < e['y'] + eh):
            return False
    return True

def occupied(m, x, y, ignore=None):
    for e in m['events']:
        if e is ignore:
            continue
        ew, eh = size(e)
        if e['x'] <= x < e['x'] + ew and e['y'] <= y < e['y'] + eh:
            return True
    return False

def move(m, event, x, y):
    w, h = size(event)
    if x < 0 or y < 0 or (x + w > m['width']) or (y + h > m['height']):
        raise ValueError('Клетка за пределами карты')
    if not rect_free(m, x, y, w, h, event):
        raise ValueError('Клетка занята другим событием')
    event['x'] = x
    event['y'] = y

def reshape(m, event, x, y, w, h):
    if any((type(v) is not int for v in (x, y, w, h))) or w < 1 or h < 1 or (w > MAX_SIDE) or (h > MAX_SIDE):
        raise ValueError('Размер — целые числа от 1 до ' + str(MAX_SIDE))
    if x < 0 or y < 0 or x + w > m['width'] or (y + h > m['height']):
        raise ValueError('Событие выходит за пределы карты')
    if not rect_free(m, x, y, w, h, event):
        raise ValueError('Область пересекается с другим событием')
    event['x'] = x
    event['y'] = y
    if (w, h) == (1, 1):
        event.pop('w', None)
        event.pop('h', None)
    else:
        event['w'] = w
        event['h'] = h

def resize(m, event, w, h):
    reshape(m, event, event['x'], event['y'], w, h)

def parse_size(text):
    parts = [p for p in re.split('[xх×*,;:\\s]+', text.strip().lower()) if p]
    if len(parts) != 2 or not all((p.isdecimal() for p in parts)):
        raise ValueError('Введите ширину и высоту, например 3x2')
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
    cell = nearest_free(m, x, y, w, h)
    if cell is None:
        raise ValueError('На карте нет свободных клеток')
    new = copy_event(clip)
    new['x'], new['y'] = cell
    m['events'].append(new)
    return new

def duplicate(m, event):
    w, h = size(event)
    return paste(m, event, event['x'] + w, event['y'])
