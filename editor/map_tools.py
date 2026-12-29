import copy
from support.i18n import _


def command_lists(commands):
    yield commands
    for c in list(commands):
        if c['type'] == 'if':
            yield from command_lists(c['then'])
            yield from command_lists(c['else'])
        elif c['type'] == 'choice':
            for option in c['options']:
                yield from command_lists(option['commands'])
            if c.get('cancel') is not None:
                yield from command_lists(c['cancel'])


def project_lists(project, skip=None):
    for mid, m in project['maps'].items():
        if mid == skip:
            continue
        for e in m['events']:
            for pg in e['pages']:
                yield from command_lists(pg['commands'])


def links_to(project, key):
    total = 0
    where = []
    for mid in project['maps']:
        if mid == key:
            continue
        count = 0
        for lst in project_lists({'maps': {mid: project['maps'][mid]}}):
            count += sum((1 for c in lst if c['type'] == 'transfer' and c.get('target') == key))
        if count:
            total += count
            where.append(mid)
    return total, where


def rename_map(project, old, new):
    new = new.strip()
    if not new:
        raise ValueError(_('Имя локации не может быть пустым'))
    if old not in project['maps']:
        raise ValueError(_('Такой локации нет'))
    if new == old:
        return 0
    if new in project['maps']:
        raise ValueError(_('Локация с таким именем уже есть'))
    project['maps'] = {(new if k == old else k): v for k, v in project['maps'].items()}
    if project['start_map'] == old:
        project['start_map'] = new
    changed = 0
    for lst in project_lists(project):
        for c in lst:
            if c['type'] == 'transfer' and c.get('target') == old:
                c['target'] = new
                changed += 1
    return changed


def delete_map(project, key, drop_links=False):
    maps = project['maps']
    if key not in maps:
        raise ValueError(_('Такой локации нет'))
    if len(maps) <= 1:
        raise ValueError(_('Нужна хотя бы одна локация'))
    total, _ignored = links_to(project, key)
    if total and (not drop_links):
        raise ValueError(_('На локацию ссылаются команды перехода'))
    del maps[key]
    if project['start_map'] == key:
        project['start_map'] = next(iter(maps))
    removed = 0
    for lst in project_lists(project):
        before = len(lst)
        lst[:] = [c for c in lst if not (c['type'] == 'transfer' and c.get('target') == key)]
        removed += before - len(lst)
    return removed


def empty_project(template, key, map_data):
    p = copy.deepcopy(template)
    p['maps'] = {key: map_data}
    p['start_map'] = key
    p['switches'] = {}
    if 'faces' in p:
        p['faces'] = {}
    if 'portraits' in p:
        p['portraits'] = {}
    return p
