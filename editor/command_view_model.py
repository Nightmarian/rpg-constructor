from support.i18n import _
BRANCHING = ('if', 'choice', 'parallel', 'interactive')
OPS = {'==': '=', '!=': '≠', '>': '>', '>=': '≥', '<': '<', '<=': '≤'}

def wrap_text(text, width, measure):
    width = max(1, width)
    result = []
    for paragraph in str(text).replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        line = ''
        for word in paragraph.split():
            joined = line + ' ' + word if line else word
            if measure(joined) <= width:
                line = joined
                continue
            if line:
                result.append(line)
                line = ''
            for ch in word:
                if line and measure(line + ch) > width:
                    result.append(line)
                    line = ''
                line += ch
        result.append(line)
    return result or ['']

def _shown(p, text):
    if not isinstance(p, dict):
        return text
    from support.i18n import current_language
    from project import translations as tr_mod
    code = tr_mod.editing_language(p, current_language())
    return tr_mod.translate(p, code, text) if code else text


def branches(c, p=None):
    if c['type'] == 'interactive':
        result = []
        for i, layer in enumerate(c['layers']):
            layer.setdefault('commands', [])
            title = layer.get('name') or str(layer.get('file', '')).replace('\\', '/').split('/')[-1]
            result.append(('l' + str(i), _('СЛОЙ {0}: {1}').format(str(i + 1), title), layer['commands']))
        return result
    if c['type'] == 'parallel':
        return [('inside', _('ВНУТРИ БЛОКА — всё запускается одновременно'), c['commands'])]
    if c['type'] == 'if':
        result = [('then', _('ТО — условие выполнено'), c['then'])]
        if c.get('has_else', bool(c['else'])):
            result.append(('else', _('ИНАЧЕ — условие не выполнено'), c['else']))
        return result
    result = [('o' + str(i), _('ВАРИАНТ {0}: {1}').format(str(i + 1), _shown(p, o['label'])), o['commands']) for i, o in enumerate(c['options'])]
    if c.get('cancel') is not None:
        result.append(('cancel', _('ОТМЕНА (Escape)'), c['cancel']))
    return result

def seconds_text(c):
    value = c.get('seconds', 0.5)
    return _('мгновенно') if value == 0 else str(value).replace('.', ',') + ' с'

def describe(c, p):

    def switch(key):
        return key + ' — ' + p['switches'].get(key, key)

    def variable(key):
        return key + ' — ' + p.get('variables', {}).get(key, key)

    def item(key):
        return key + ' — ' + p.get('items', {}).get(key, {}).get('name', key)

    def tx(value):
        from support.i18n import current_language
        from project import translations as tr_mod
        code = tr_mod.editing_language(p, current_language())
        return tr_mod.translate(p, code, value) if code else value
    kind = c['type']
    if kind == 'text':
        suffix = ''
        if c.get('cast') is not None:
            chars = p.get('portraits', {})
            names = [chars.get(m.get('char'), {}).get('name', '?') for m in c['cast']]
            suffix = _('   [на сцене: {0}]').format(', '.join(names) if names else _('никого'))
        return _('Показать текст: {0} — {1}{2}').format(tx(c.get('name', '')), tx(c.get('text', '')), suffix)
    if kind == 'show_portrait':
        ref = c.get('portrait') or {}
        char = p.get('portraits', {}).get(ref.get('id'), {})
        pose = next((s['name'] for s in char.get('poses', []) if s['id'] == ref.get('pose')), _('основной'))
        return _('Показать портрет: {0} / {1}{2}').format(char.get('name', '?'), pose, _(' [фильтр: {0}]').format(c['preset']) if c.get('preset') else '')
    if kind == 'hide_portrait':
        return _('Убрать портрет: {0}').format(_('все') if c.get('char') == 'all' else p.get('portraits', {}).get(c.get('char'), {}).get('name', '?'))
    if kind == 'comment':
        return _('Комментарий: {0}').format(c.get('text', ''))
    if kind == 'separator':
        return '────────────────────'
    if kind == 'wait':
        return _('Ожидание: {0}').format(seconds_text(c))
    if kind in ('switch', 'self_switch'):
        return (_('Общий: {0}').format(switch(c['flag'])) if kind == 'switch' else _('Локальный: {0}').format(c['flag'])) + ' → ' + {'on': _('ВКЛ'), 'off': _('ВЫКЛ'), 'toggle': _('переключить')}[c['operation']]
    if kind == 'variable':
        return _('Переменная: {0} {1} {2}').format(variable(c['var']), {'set': '=', 'add': '+=', 'sub': '-='}[c['operation']], str(c.get('value', 0)))
    if kind == 'transfer':
        return _('Переход: {0} ({1}, {2})').format(c["target"], c["tx"], c["ty"])
    if kind == 'sound':
        return _('Проиграть звук: {0}').format(c.get('file', ''))
    if kind == 'show_image':
        return _('Показать картинку/GIF: {0}').format(c.get('file', ''))
    if kind == 'show_video':
        return _('Показать видео: {0}').format(c.get('file', ''))
    if kind == 'hide_image':
        return _('Скрыть картинку или видео')
    if kind == 'hide_hero':
        return _('Скрыть героя')
    if kind == 'show_hero':
        return _('Показать героя')
    if kind == 'fade_out':
        return _('Затемнить экран: {0}').format(seconds_text(c))
    if kind == 'fade_in':
        return _('Осветлить экран / вспышка: {0}').format(seconds_text(c))
    if kind == 'save_game':
        return _('Сохранить игру: {0}').format(_('сразу в слот {0}').format(str(c.get('slot', 1))) if c.get('mode') == 'auto' else _('окно выбора слота'))
    if kind in ('give_item', 'take_item'):
        return (_('Дать предмет: ') if kind == 'give_item' else _('Забрать предмет: ')) + item(c['item']) + ' × ' + str(c.get('count', 1))
    if kind == 'and':
        return _('Одновременно (И)')
    if kind == 'parallel':
        return _('Блок «Одновременно»: {0} шт.').format(str(len(c['commands'])))
    if kind == 'interactive':
        return _('Интерактивная картинка: {0} (слоёв: {1})').format(str(c.get('background', '')).replace('\\', '/').split('/')[-1], str(len(c.get('layers', []))))
    if kind == 'choice':
        labels = ' | '.join((tx(o['label']) for o in c['options']))
        head = tx(c.get('name', '')) + ' — ' if c.get('name') else ''
        return _('Выбор: {0}{1} [{2}]{3}').format(head, tx(c.get('text', '')), labels, _(' (Escape — отмена)') if c.get('cancel') is not None else '')
    condition = c['condition']
    parts = []
    if condition.get('switch'):
        parts.append(switch(condition['switch']) + (_(' = ВКЛ') if condition.get('value', True) else _(' = ВЫКЛ')))
    if condition.get('self'):
        parts.append(_('Локальный {0}{1}').format(condition['self'], _(' = ВКЛ') if condition.get('self_value', True) else _(' = ВЫКЛ')))
    if condition.get('var'):
        parts.append(variable(condition['var']) + ' ' + OPS.get(condition.get('op', '>='), '≥') + ' ' + str(condition.get('var_value', 0)))
    if condition.get('item'):
        parts.append(_('Предмет {0} {1} {2}').format(item(condition['item']), OPS.get(condition.get('item_op', '>='), '≥'), str(condition.get('item_value', 1))))
    return _('Если {0}').format(' и '.join(parts) or _('всегда'))

def short(c, p):
    return describe(c, p).split(':')[0]

def and_label(commands, i, p):
    before = short(commands[i - 1], p) if i > 0 else _('— нет команды')
    after = short(commands[i + 1], p) if i + 1 < len(commands) else _('— НЕТ СЛЕДУЮЩЕЙ КОМАНДЫ')
    return _('ОДНОВРЕМЕННО (И): [{0}] + [{1}]').format(before, after)

def bracket_roles(commands):
    roles = {}
    count = len(commands)
    groups = []
    for j, c in enumerate(commands):
        if c['type'] != 'and':
            continue
        if groups and groups[-1][-1] + 2 == j:
            groups[-1].append(j)
        else:
            groups.append([j])
    for group in groups:
        start = max(0, group[0] - 1)
        end = min(count - 1, group[-1] + 1)
        for k in range(start, end + 1):
            roles[k] = '┌─ ' if k == start else '└─ ' if k == end else '├─ '
    return roles

def build_rows(items, p, width, measure):
    rows = []

    def fill(parent, commands, path, depth):
        roles = bracket_roles(commands)
        number = 0
        for i, c in enumerate(commands):
            key = 'c' + path + str(i)
            kind = c['type']
            if kind in ('comment', 'separator'):
                numbered = ''
            else:
                number += 1
                numbered = str(number) + '. '
            branching = kind in BRANCHING
            if kind == 'and':
                tag = 'and'
            elif i in roles and (not branching):
                tag = 'linked'
            else:
                tag = 'branch' if branching else 'note' if kind in ('comment', 'separator') else 'even' if i % 2 == 0 else 'odd'
            prefix = roles.get(i, '') if not branching else ''
            available = max(40, width - 44 - depth * 20 - (20 if branching else 0) - measure('    ') - measure('├─ '))
            label = and_label(commands, i, p) if kind == 'and' else describe(c, p)
            lines = wrap_text(numbered + label, available, measure)
            for part, line in enumerate(lines):
                text = prefix + line if part == 0 else '    ' + ('│  ' if prefix else '') + line
                rows.append(dict(key=key if part == 0 else key + '_line' + str(part), parent=parent if part == 0 or not branching else key, text=text, items=commands, index=i, branch=False, command=c, tag=tag, owner=key))
            if branching:
                for branch, title, branch_items in branches(c, p):
                    branch_key = key + '_' + branch
                    rows.append(dict(key=branch_key, parent=key, text=title, items=branch_items, index=None, branch=True, command=None, tag='branch', owner=branch_key))
                    fill(branch_key, branch_items, path + str(i) + '_' + branch + '_', depth + 2)
    fill('', items, '', 0)
    return rows

def max_depth(items):
    return max((2 + max((max_depth(b[2]) for b in branches(c)), default=0) for c in items if c['type'] in BRANCHING), default=0)
