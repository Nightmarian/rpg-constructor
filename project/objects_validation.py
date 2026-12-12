import math

LAYERS = ('below', 'normal', 'above')
BLENDS = ('normal', 'multiply', 'screen', 'add')
MAX_ZONES = 32
LIMIT = 10000000

def number(v, lo, hi):
    return type(v) in (int, float) and math.isfinite(v) and (lo <= v <= hi)

def check_zone(zone):
    if type(zone) not in (list, tuple) or len(zone) != 4:
        raise ValueError('Invalid collision zone')
    x, y, w, h = zone
    if not (number(x, -LIMIT, LIMIT) and number(y, -LIMIT, LIMIT) and number(w, 0.01, LIMIT) and number(h, 0.01, LIMIT)):
        raise ValueError('Invalid collision zone')

def check_definition(key, d, p):
    if not isinstance(key, str) or not key or type(d) is not dict:
        raise ValueError('Invalid object definition')
    profile = d.get('profile')
    spec = p['profiles'].get(profile) if isinstance(profile, str) else None
    if spec is None or spec['kind'] != 'object':
        raise ValueError('Object graphics missing or not an object: ' + key)
    frame = d.get('frame', 0)
    if type(frame) is not int or not 0 <= frame < spec['counts'][0]:
        raise ValueError('Invalid object frame: ' + key)
    if d.get('layer', 'normal') not in LAYERS:
        raise ValueError('Invalid object layer: ' + key)
    if d.get('blend', 'normal') not in BLENDS:
        raise ValueError('Invalid object blend mode: ' + key)
    if not number(d.get('opacity', 1.0), 0, 1):
        raise ValueError('Invalid object opacity: ' + key)
    if not number(d.get('sort_offset', 0), -LIMIT, LIMIT):
        raise ValueError('Invalid object sort offset: ' + key)
    if not number(d.get('z', 0), -1000, 1000):
        raise ValueError('Invalid object layer order: ' + key)
    if not isinstance(d.get('name', ''), str):
        raise ValueError('Invalid object name: ' + key)
    zones = d.get('zones', [])
    if type(zones) is not list or len(zones) > MAX_ZONES:
        raise ValueError('Invalid collision zones: ' + key)
    for zone in zones:
        check_zone(zone)

def check(p):
    defs = p.get('object_defs', {})
    if type(defs) is not dict:
        raise ValueError('Invalid object library')
    for key, d in defs.items():
        check_definition(key, d, p)
    for mid, m in p['maps'].items():
        items = m.get('objects', [])
        if type(items) is not list:
            raise ValueError('Invalid objects list: ' + mid)
        seen = set()
        for o in items:
            if type(o) is not dict or not isinstance(o.get('id'), str) or (not o['id']) or (o['id'] in seen):
                raise ValueError('Invalid or duplicate object ID: ' + mid)
            seen.add(o['id'])
            if not isinstance(o.get('def'), str) or o['def'] not in defs:
                raise ValueError('Missing object definition: ' + mid)
            if not number(o.get('x'), -LIMIT, LIMIT) or not number(o.get('y'), -LIMIT, LIMIT):
                raise ValueError('Invalid object position: ' + mid)
            if not number(o.get('sort_offset', 0), -LIMIT, LIMIT):
                raise ValueError('Invalid object sort offset: ' + mid)
