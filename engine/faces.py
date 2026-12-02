import os
from functools import lru_cache
from PIL import Image

def check(faces):
    if type(faces) is not dict:
        raise ValueError('Invalid avatars')
    for fid, face in faces.items():
        if type(fid) is not str or not fid or type(face) is not dict:
            raise ValueError('Invalid avatar')
        if type(face.get('name')) is not str or not face['name'].strip():
            raise ValueError('Invalid avatar name')
        emotions = face.get('emotions')
        if type(emotions) is not list:
            raise ValueError('Invalid avatar emotions')
        seen = set()
        for e in emotions:
            if type(e) is not dict or type(e.get('id')) is not str or not e['id'] or e['id'] in seen:
                raise ValueError('Invalid emotion id')
            seen.add(e['id'])
            if type(e.get('name')) is not str or not e['name'].strip():
                raise ValueError('Invalid emotion name')
            if type(e.get('file')) is not str or not e['file']:
                raise ValueError('Missing emotion file')
            cols = e.get('cols', 1)
            rows = e.get('rows', 1)
            index = e.get('index', 0)
            if any((type(v) is not int for v in (cols, rows, index))) or not (1 <= cols <= 64 and 1 <= rows <= 64) or not 0 <= index < cols * rows:
                raise ValueError('Invalid emotion grid')

def find(p, ref):
    if type(ref) is not dict:
        return None
    face = p.get('faces', {}).get(ref.get('id'))
    if face is None:
        return None
    return next((e for e in face['emotions'] if e['id'] == ref.get('emotion')), None)

def check_ref(p, ref):
    if find(p, ref) is None:
        raise ValueError('Missing avatar or emotion')

def resolve(p, ref):
    e = find(p, ref) if ref else None
    if e is None:
        return None
    return dict(file=e['file'], cols=e.get('cols', 1), rows=e.get('rows', 1), index=e.get('index', 0))

def walk(items):
    for c in items:
        yield c
        yield from walk(c.get('then') or [])
        yield from walk(c.get('else') or [])
        for option in c.get('options') or []:
            yield from walk(option.get('commands') or [])
        yield from walk(c.get('cancel') or [])

def uses(p):
    found = set()
    for m in p['maps'].values():
        for e in m['events']:
            for pg in e['pages']:
                for c in walk(pg['commands']):
                    ref = c.get('face')
                    if isinstance(ref, dict):
                        found.add((ref.get('id'), ref.get('emotion')))
    return found

@lru_cache(maxsize=64)
def _load(file, stamp):
    return Image.open(file).convert('RGBA')

def cell(file, cols=1, rows=1, index=0):
    image = _load(file, os.path.getmtime(file))
    cw = image.width // cols
    ch = image.height // rows
    x = index % cols * cw
    y = index // cols * ch
    return image.crop((x, y, x + cw, y + ch))
