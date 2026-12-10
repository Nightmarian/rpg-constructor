import uuid

KINDS = ('background', 'actors', 'image')

def special(kind):
    if kind == 'background':
        return dict(kind='background', id='background', name='Фон карты', visible=True)
    return dict(kind='actors', id='actors', name='Герой и объекты', visible=True)

def stack(m):
    items = []
    seen = set()
    for layer in m.get('layers') or []:
        if not isinstance(layer, dict) or layer.get('kind') not in KINDS:
            continue
        kind = layer['kind']
        if kind != 'image':
            if kind in seen:
                continue
            seen.add(kind)
        items.append(layer)
    if 'background' not in seen:
        items.insert(0, special('background'))
    if 'actors' not in seen:
        index = next((i for i, l in enumerate(items) if l['kind'] == 'background'), -1) + 1
        items.insert(index, special('actors'))
    return items

def ensure(m):
    m['layers'] = stack(m)
    return m['layers']

def new_layer(file, name, frames=1):
    return dict(kind='image', id='layer_' + uuid.uuid4().hex[:8], name=name, file=file, visible=True, opacity=1.0, blend='normal', parallax=1.0, scroll_x=0.0, scroll_y=0.0, offset_x=0.0, offset_y=0.0, scale=1.0, repeat='none', frames=int(frames), fps=8.0)
