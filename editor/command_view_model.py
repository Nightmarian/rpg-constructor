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

def branches(c):
    if c['type'] == 'interactive':
        result = []
        for i, layer in enumerate(c['layers']):
            layer.setdefault('commands', [])
            title = layer.get('name') or str(layer.get('file', '')).replace('\\', '/').split('/')[-1]
            result.append(('l' + str(i), 'СЛОЙ ' + str(i + 1) + ': ' + title, layer['commands']))
        return result
    if c['type'] == 'parallel':
        return [('inside', 'ВНУТРИ БЛОКА — всё запускается одновременно', c['commands'])]
    if c['type'] == 'if':
        result = [('then', 'ТО — условие выполнено', c['then'])]
        if c.get('has_else', bool(c['else'])):
            result.append(('else', 'ИНАЧЕ — условие не выполнено', c['else']))
        return result
    result = [('o' + str(i), 'ВАРИАНТ ' + str(i + 1) + ': ' + o['label'], o['commands']) for i, o in enumerate(c['options'])]
    if c.get('cancel') is not None:
        result.append(('cancel', 'ОТМЕНА (Escape)', c['cancel']))
    return result

def seconds_text(c):
    value = c.get('seconds', 0.5)
    return 'мгновенно' if value == 0 else str(value).replace('.', ',') + ' с'

def describe(c, p):

    def switch(key):
        return key + ' — ' + p['switches'].get(key, key)

    def variable(key):
        return key + ' — ' + p.get('variables', {}).get(key, key)

    def item(key):
        return key + ' — ' + p.get('items', {}).get(key, {}).get('name', key)
    kind = c['type']
    if kind == 'text':
        suffix = ''
        if c.get('cast') is not None:
            chars = p.get('portraits', {})
            names = [chars.get(m.get('char'), {}).get('name', '?') for m in c['cast']]
            suffix = '   [на сцене: ' + (', '.join(names) if names else 'никого') + ']'
        return 'Показать текст: ' + c.get('name', '') + ' — ' + c.get('text', '') + suffix
    if kind == 'show_portrait':
        ref = c.get('portrait') or {}
        char = p.get('portraits', {}).get(ref.get('id'), {})
        pose = next((s['name'] for s in char.get('poses', []) if s['id'] == ref.get('pose')), 'основной')
        return 'Показать портрет: ' + char.get('name', '?') + ' / ' + pose + (' [фильтр: ' + c['preset'] + ']' if c.get('preset') else '')
    if kind == 'hide_portrait':
        return 'Убрать портрет: ' + ('все' if c.get('char') == 'all' else p.get('portraits', {}).get(c.get('char'), {}).get('name', '?'))
    if kind == 'comment':
        return 'Комментарий: ' + c.get('text', '')
    if kind == 'separator':
        return '────────────────────'
    if kind == 'wait':
        return 'Ожидание: ' + seconds_text(c)
    if kind in ('switch', 'self_switch'):
        return ('Общий: ' + switch(c['flag']) if kind == 'switch' else 'Локальный: ' + c['flag']) + ' → ' + {'on': 'ВКЛ', 'off': 'ВЫКЛ', 'toggle': 'переключить'}[c['operation']]
    if kind == 'variable':
        return 'Переменная: ' + variable(c['var']) + ' ' + {'set': '=', 'add': '+=', 'sub': '-='}[c['operation']] + ' ' + str(c.get('value', 0))
    if kind == 'transfer':
        return f'Переход: {c["target"]} ({c["tx"]}, {c["ty"]})'
    if kind == 'sound':
        return 'Проиграть звук: ' + c.get('file', '')
    if kind == 'show_image':
        return 'Показать картинку/GIF: ' + c.get('file', '')
    if kind == 'show_video':
        return 'Показать видео: ' + c.get('file', '')
    if kind == 'hide_image':
        return 'Скрыть картинку или видео'
    if kind == 'hide_hero':
        return 'Скрыть героя'
    if kind == 'show_hero':
        return 'Показать героя'
    if kind == 'fade_out':
        return 'Затемнить экран: ' + seconds_text(c)
    if kind == 'fade_in':
        return 'Осветлить экран / вспышка: ' + seconds_text(c)
    if kind == 'save_game':
        return 'Сохранить игру: ' + ('сразу в слот ' + str(c.get('slot', 1)) if c.get('mode') == 'auto' else 'окно выбора слота')
    if kind in ('give_item', 'take_item'):
        return ('Дать предмет: ' if kind == 'give_item' else 'Забрать предмет: ') + item(c['item']) + ' × ' + str(c.get('count', 1))
    if kind == 'and':
        return 'Одновременно (И)'
    if kind == 'parallel':
        return 'Блок «Одновременно»: ' + str(len(c['commands'])) + ' шт.'
    if kind == 'interactive':
        return 'Интерактивная картинка: ' + str(c.get('background', '')).replace('\\', '/').split('/')[-1] + ' (слоёв: ' + str(len(c.get('layers', []))) + ')'
    if kind == 'choice':
        labels = ' | '.join((o['label'] for o in c['options']))
        head = c.get('name', '') + ' — ' if c.get('name') else ''
        return 'Выбор: ' + head + c.get('text', '') + ' [' + labels + ']' + (' (Escape — отмена)' if c.get('cancel') is not None else '')
    condition = c['condition']
    parts = []
    if condition.get('switch'):
        parts.append(switch(condition['switch']) + (' = ВКЛ' if condition.get('value', True) else ' = ВЫКЛ'))
    if condition.get('self'):
        parts.append('Локальный ' + condition['self'] + (' = ВКЛ' if condition.get('self_value', True) else ' = ВЫКЛ'))
    if condition.get('var'):
        parts.append(variable(condition['var']) + ' ' + OPS.get(condition.get('op', '>='), '≥') + ' ' + str(condition.get('var_value', 0)))
    if condition.get('item'):
        parts.append('Предмет ' + item(condition['item']) + ' ' + OPS.get(condition.get('item_op', '>='), '≥') + ' ' + str(condition.get('item_value', 1)))
    return 'Если ' + (' и '.join(parts) or 'всегда')

def short(c, p):
    return describe(c, p).split(':')[0]

def and_label(commands, i, p):
    before = short(commands[i - 1], p) if i > 0 else '— нет команды'
    after = short(commands[i + 1], p) if i + 1 < len(commands) else '— НЕТ СЛЕДУЮЩЕЙ КОМАНДЫ'
    return 'ОДНОВРЕМЕННО (И): [' + before + '] + [' + after + ']'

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
                for branch, title, branch_items in branches(c):
                    branch_key = key + '_' + branch
                    rows.append(dict(key=branch_key, parent=key, text=title, items=branch_items, index=None, branch=True, command=None, tag='branch', owner=branch_key))
                    fill(branch_key, branch_items, path + str(i) + '_' + branch + '_', depth + 2)
    fill('', items, '', 0)
    return rows

def max_depth(items):
    return max((2 + max((max_depth(b[2]) for b in branches(c)), default=0) for c in items if c['type'] in BRANCHING), default=0)
