import copy
import uuid

SUFFIX = ' (копия)'

def inside(m, x, y):
    return 0 <= x < m['width'] and 0 <= y < m['height']

def occupied(m, x, y, ignore=None):
    return any((e['x'] == x and e['y'] == y and (e is not ignore) for e in m['events']))

def move(m, event, x, y):
    if not inside(m, x, y):
        raise ValueError('Клетка за пределами карты')
    if occupied(m, x, y, event):
        raise ValueError('Клетка занята другим событием')
    event['x'] = x
    event['y'] = y

def copy_event(event):
    new = copy.deepcopy(event)
    new['id'] = 'event_' + uuid.uuid4().hex[:10]
    name = event.get('name')
    if name and (not name.endswith(SUFFIX)):
        new['name'] = name + SUFFIX
    return new

def nearest_free(m, x, y):
    x = min(max(x, 0), m['width'] - 1)
    y = min(max(y, 0), m['height'] - 1)
    for r in range(max(m['width'], m['height']) + 1):
        ring = [(x + dx, y + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if max(abs(dx), abs(dy)) == r]
        ring.sort(key=lambda c: (abs(c[0] - x) + abs(c[1] - y), c[1], c[0]))
        for cx, cy in ring:
            if inside(m, cx, cy) and (not occupied(m, cx, cy)):
                return (cx, cy)
    return None

def paste(m, clip, x, y):
    cell = nearest_free(m, x, y)
    if cell is None:
        raise ValueError('На карте нет свободных клеток')
    new = copy_event(clip)
    new['x'], new['y'] = cell
    m['events'].append(new)
    return new

def duplicate(m, event):
    return paste(m, event, event['x'] + 1, event['y'])
