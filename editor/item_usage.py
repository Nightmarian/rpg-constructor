from support.i18n import _
LIMIT = 15
ACTIONS = {'give_item': _('команда «Дать предмет»'), 'take_item': _('команда «Забрать предмет»')}


def _walk(node, where, found):
    if isinstance(node, dict):
        if node.get('item') and 'item' in node:
            found.append((where, node))
        for value in node.values():
            _walk(value, where, found)
    elif isinstance(node, list):
        for value in node:
            _walk(value, where, found)


def find_usage(project, key):
    """Список мест, где предмет key встречается в событиях и в использовании других предметов."""
    places = []
    for map_id, m in project.get('maps', {}).items():
        for event in m.get('events', []):
            title = str(event.get('name') or event.get('id', '?'))
            spot = _('Карта «%s», событие «%s» (%s, %s)') % (map_id, title, event.get('x', '?'), event.get('y', '?'))
            for number, page in enumerate(event.get('pages', []), 1):
                hits = []
                _walk(page, None, hits)
                for _ignored, node in hits:
                    if node.get('item') == key:
                        places.append(_('%s, страница %d: %s') % (spot, number, ACTIONS.get(node.get('type'), _('условие «есть предмет»'))))
    for other, item in project.get('items', {}).items():
        if other == key:
            continue
        hits = []
        _walk(item.get('on_use', []), None, hits)
        for _ignored, node in hits:
            if node.get('item') == key:
                places.append(_('Предмет «%s», использование: %s') % (item.get('name', other), ACTIONS.get(node.get('type'), _('условие «есть предмет»'))))
    return places


def describe_usage(name, places):
    lines = [_('Предмет «%s» используется:') % name, '']
    lines += ['• ' + text for text in places[:LIMIT]]
    if len(places) > LIMIT:
        lines.append(_('…и ещё %d.') % (len(places) - LIMIT))
    lines += ['', _('Если удалить его, проект не сохранится, пока вы не уберёте эти команды и условия. Всё равно удалить?')]
    return '\n'.join(lines)
