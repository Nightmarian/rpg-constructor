def usage(p, key):
    pages = sum((1 for m in p['maps'].values() for e in m['events'] for pg in e['pages'] if pg['profile'] == key))
    objects = sum((1 for d in p.get('object_defs', {}).values() if d.get('profile') == key))
    return dict(hero=p['hero'] == key, pages=pages, objects=objects)

def description(u):
    parts = []
    if u['hero']:
        parts.append('текущий герой')
    if u['pages']:
        parts.append('страниц событий: ' + str(u['pages']))
    if u['objects']:
        parts.append('объектов в библиотеке: ' + str(u['objects']))
    return ', '.join(parts)

def rename(p, key, name):
    name = name.strip()
    if not name:
        raise ValueError('Введите название')
    if key not in p['profiles']:
        raise ValueError('Графика не найдена')
    p['profiles'][key]['name'] = name

def remove(p, key):
    if key not in p['profiles']:
        raise ValueError('Графика не найдена')
    u = usage(p, key)
    if u['hero'] or u['pages'] or u['objects']:
        raise ValueError('Нельзя удалить, графика используется: ' + description(u))
    del p['profiles'][key]

def set_hero(p, key):
    spec = p['profiles'].get(key)
    if spec is None or spec['kind'] != 'character':
        raise ValueError('Героем может быть только персонаж')
    p['hero'] = key
