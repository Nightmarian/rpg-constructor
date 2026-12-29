import math
import uuid
from support.i18n import _

RANK = {'below': 0, 'normal': 1, 'above': 2}

def definitions(p):
    return p.setdefault('object_defs', {})

ZDEFAULT = {'below': -100, 'normal': 0, 'above': 100}

def z_of(od):
    z = od.get('z')
    return z if z is not None else ZDEFAULT.get(od.get('layer', 'normal'), 0)

def order_key(o, od):
    return o['y'] + od.get('sort_offset', 0) + o.get('sort_offset', 0)

def draw_order(m, defs):
    items = []
    for o in m.get('objects', []):
        od = defs.get(o['def'])
        if od is not None:
            items.append((RANK.get(od.get('layer', 'normal'), 1), (z_of(od), order_key(o, od)), o, od))
    items.sort(key=lambda item: item[1])
    return items

def reorder(a, o, mode):
    items = draw_order(a.world.map, definitions(a.project))
    index = next((i for i, item in enumerate(items) if item[2] is o), None)
    if index is None:
        return False
    rank = items[index][0]
    group = [(item[0], item[1][1], item[2], item[3]) for item in items if item[0] == rank]
    pos = next(i for i, item in enumerate(group) if item[2] is o)
    od = group[pos][3]
    if mode == 'up':
        if pos == len(group) - 1:
            return False
        wanted = group[pos + 1][1] + 0.001
    elif mode == 'down':
        if pos == 0:
            return False
        wanted = group[pos - 1][1] - 0.001
    elif mode == 'top':
        if pos == len(group) - 1:
            return False
        wanted = group[-1][1] + 1
    elif mode == 'bottom':
        if pos == 0:
            return False
        wanted = group[0][1] - 1
    else:
        return False
    base = o['y'] + od.get('sort_offset', 0)
    o['sort_offset'] = round(max(-1000000, min(1000000, wanted - base)), 3)
    return True

def bounds(a, o, od):
    sprite, anchor = a.scene.resources.sprite(od['profile'], 0, od.get('frame', 0))
    if sprite is None:
        return None
    left = o['x'] - anchor[0]
    top = o['y'] - anchor[1]
    return (sprite, left, top, left + sprite.width, top + sprite.height)

def find(a, x, y):
    for _ignored, _ignored, o, od in reversed(draw_order(a.world.map, definitions(a.project))):
        box = bounds(a, o, od)
        if box is None:
            continue
        sprite, left, top, right, bottom = box
        if not (left <= x < right and top <= y < bottom):
            continue
        px = min(sprite.width - 1, max(0, int(x - left)))
        py = min(sprite.height - 1, max(0, int(y - top)))
        if sprite.getpixel((px, py))[3] > 16:
            return o
    return None

def current(a):
    return next((o for o in a.world.map.get('objects', []) if o['id'] == a.selected_object), None)

def title(a, o):
    od = definitions(a.project).get(o['def'], {})
    return od.get('name') or o['def']

def snapped(m, x, y):
    t = m['tile_size']
    return ((math.floor(x / t) + 0.5) * t, (math.floor(y / t) + 1) * t)

def place(a, x, y):
    key = a.object_def
    if key not in definitions(a.project):
        return None
    m = a.world.map
    if a.object_snap.get():
        x, y = snapped(m, x, y)
    objects = m.setdefault('objects', [])
    used = {o['id'] for o in objects}
    while True:
        oid = key + '_' + uuid.uuid4().hex[:6]
        if oid not in used:
            break
    o = {'id': oid, 'def': key, 'x': round(x, 2), 'y': round(y, 2)}
    objects.append(o)
    return o

def move(a, o, x, y, offset=(0, 0)):
    if a.object_snap.get():
        x, y = snapped(a.world.map, x, y)
    else:
        x += offset[0]
        y += offset[1]
    o['x'] = round(x, 2)
    o['y'] = round(y, 2)

def remove(a, o):
    a.world.map['objects'].remove(o)
    if a.selected_object == o['id']:
        a.selected_object = None
    if a.drag_object == o['id']:
        a.drag_object = None

def mark(a):
    a.dirty = True
    a.invalidate()

def select(a, o, x, y):
    a.selected_object = o['id']
    a.drag_object = o['id']
    a.drag_offset = (o['x'] - x, o['y'] - y)

def paint(a, x, y, erase, drag):
    if erase:
        if not drag:
            o = find(a, x, y)
            if o is not None:
                remove(a, o)
                mark(a)
        return
    if drag:
        o = current(a)
        if o is not None and a.drag_object == o['id']:
            move(a, o, x, y, a.drag_offset)
            mark(a)
        return
    a.drag_object = None
    o = find(a, x, y)
    if o is not None:
        select(a, o, x, y)
        a.status.set(_('Выбран объект: {0}. Тяните мышью, Delete или правая кнопка — удалить, двойной щелчок — свойства.').format(title(a, o)))
        a.invalidate()
        return
    o = place(a, x, y)
    if o is None:
        a.status.set(_('Сначала выберите объект в списке или создайте его: «Библиотека объектов…».'))
        return
    select(a, o, x, y)
    a.status.set(_('Поставлен объект: {0}. Можно сразу тащить мышью.').format(title(a, o)))
    mark(a)
