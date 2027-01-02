import math
import operator

COMPARE = {'==': operator.eq, '!=': operator.ne, '>': operator.gt, '>=': operator.ge, '<': operator.lt, '<=': operator.le}
VAR_LIMIT = 999999
PARALLEL_OK = ('sound', 'show_image', 'show_video', 'hide_image', 'text', 'choice', 'hide_hero', 'show_hero', 'fade_out', 'fade_in', 'switch', 'self_switch', 'variable', 'give_item', 'take_item', 'comment', 'separator')

def page(name='Состояние', profile='none', frame=0, commands=None, condition=None):
    return dict(name=name, profile=profile, frame=frame, direction=0, trigger='action', condition=condition or {}, commands=commands or [])

def condition_ok(condition, flags, self_flags, event_key=''):
    if condition.get('switch'):
        if bool(flags.get(condition['switch'], False)) != bool(condition.get('value', True)):
            return False
    if condition.get('self'):
        if bool(self_flags.get(event_key + ':' + condition['self'], False)) != bool(condition.get('self_value', True)):
            return False
    if condition.get('var'):
        current = flags.get('var:' + condition['var'], 0)
        if not COMPARE[condition.get('op', '>=')](current, condition.get('var_value', 0)):
            return False
    if condition.get('item'):
        if not COMPARE[condition.get('item_op', '>=')](flags.get('item:' + condition['item'], 0), condition.get('item_value', 1)):
            return False
    return True

def active_page(event, flags, self_flags, event_key):
    return next((p for p in reversed(event['pages']) if condition_ok(p.get('condition', {}), flags, self_flags, event_key)), None)

def validate(p):
    from engine.dialogue_style import check as check_style
    from engine.faces import check as check_faces, check_ref
    if p.get('format_version') != 8:
        raise ValueError('Unsupported project format')
    if not p.get('maps') or p.get('start_map') not in p['maps']:
        raise ValueError('Invalid maps/start map')
    for key, lo, hi in (('speed', 1, 2000), ('animation_fps', 1, 60), ('camera_zoom', 0.25, 4), ('font_size', 12, 48)):
        v = p[key]
        if type(v) not in (int, float) or not math.isfinite(v) or (not lo <= v <= hi):
            raise ValueError('Invalid ' + key)
    for key in ('reach_object', 'reach_area'):
        if key in p:
            v = p[key]
            if type(v) not in (int, float) or not math.isfinite(v) or not 0.5 <= v <= 5:
                raise ValueError('Invalid ' + key)
    if 'reach' in p:
        v = p['reach']
        if type(v) not in (int, float) or not math.isfinite(v) or not 0.1 <= v <= 10:
            raise ValueError('Invalid reach')
    if 'dialogue_style' in p:
        check_style(p['dialogue_style'])
    if 'faces' in p:
        check_faces(p['faces'])
    if 'portraits' in p or 'portrait_dim' in p:
        from engine.portraits import check as check_portraits
        check_portraits(p.get('portraits', {}), p.get('portrait_dim'))
    if 'menu' in p:
        from project.menu_config import check as check_menu
        check_menu(p['menu'])
    w, h = p['output_size']
    if type(w) is not int or type(h) is not int or (not (180 <= w <= 3840 and 180 <= h <= 3840)) or w * h > 3840 * 2160 or w % 2 or h % 2 or (not 0.4 <= w / h <= 2.4):
        raise ValueError('Недопустимый размер видео: стороны чётные, от 180 до 3840, площадь не больше 3840×2160, соотношение сторон от 2:5 до 12:5')
    if p['hero'] not in p['profiles'] or p['profiles'][p['hero']]['kind'] != 'character':
        raise ValueError('Invalid hero profile')

    def check_condition(c):
        if c.get('switch') and c['switch'] not in p['switches']:
            raise ValueError('Missing switch')
        if c.get('self') and c['self'] not in ('A', 'B', 'C', 'D'):
            raise ValueError('Invalid local switch')
        if c.get('var'):
            if c['var'] not in p.get('variables', {}):
                raise ValueError('Missing variable')
            if c.get('op', '>=') not in COMPARE:
                raise ValueError('Invalid variable comparison')
            if type(c.get('var_value', 0)) is not int or abs(c.get('var_value', 0)) > VAR_LIMIT:
                raise ValueError('Invalid variable value')
        if c.get('item'):
            if c['item'] not in p.get('items', {}):
                raise ValueError('Missing item')
            if c.get('item_op', '>=') not in COMPARE:
                raise ValueError('Invalid item comparison')
            if type(c.get('item_value', 1)) is not int or not 0 <= c.get('item_value', 1) <= 999:
                raise ValueError('Invalid item count')

    def seconds_ok(value):
        return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 10

    def commands(items, depth=0):
        if depth > 20:
            raise ValueError('Condition nesting exceeds 20')
        for c in items:
            kind = c['type']
            if kind == 'if':
                check_condition(c['condition'])
                commands(c['then'], depth + 1)
                commands(c['else'], depth + 1)
            elif kind == 'choice':
                options = c.get('options')
                if type(options) is not list or not 2 <= len(options) <= 10:
                    raise ValueError('Invalid choice options')
                if type(c.get('name', '')) is not str or type(c.get('text', '')) is not str:
                    raise ValueError('Invalid choice text')
                if 'style' in c:
                    check_style(c['style'], True)
                if c.get('face') is not None:
                    check_ref(p, c['face'])
                for option in options:
                    label = option.get('label') if isinstance(option, dict) else None
                    if type(label) is not str or not label.strip() or len(label) > 60 or type(option.get('commands')) is not list:
                        raise ValueError('Invalid choice option')
                    commands(option['commands'], depth + 1)
                cancel = c.get('cancel')
                if cancel is not None:
                    if type(cancel) is not list:
                        raise ValueError('Invalid choice cancel branch')
                    commands(cancel, depth + 1)
            elif kind == 'parallel':
                inner = c.get('commands')
                if type(inner) is not list or len(inner) > 30:
                    raise ValueError('Invalid parallel block')
                if any((i.get('type') not in PARALLEL_OK for i in inner)):
                    raise ValueError('Unsupported command inside parallel block')
                if sum((1 for i in inner if i.get('type') in ('text', 'choice'))) > 1:
                    raise ValueError('Only one text or choice is allowed in a parallel block')
                commands(inner, depth + 1)
            elif kind == 'text':
                if c.get('speaker') is not None and c['speaker'] not in (p.get('portraits') or {}):
                    raise ValueError('Invalid speaker')
                cast = c.get('cast')
                if cast is not None:
                    from engine.portraits import PRESETS
                    if type(cast) is not list or len(cast) > 8:
                        raise ValueError('Invalid cast')
                    seen = set()
                    for m in cast:
                        if type(m) is not dict or type(m.get('char')) is not str or m['char'] not in (p.get('portraits') or {}) or m['char'] in seen:
                            raise ValueError('Invalid cast member')
                        seen.add(m['char'])
                        if m.get('preset') is not None and m['preset'] not in PRESETS:
                            raise ValueError('Invalid cast preset')
                if 'style' in c:
                    check_style(c['style'], True)
                if c.get('face') is not None:
                    check_ref(p, c['face'])
                voice = c.get('voice')
                if voice is not None:
                    if type(voice) is not dict:
                        raise ValueError('Invalid voice')
                    for lang, path in voice.items():
                        if type(lang) is not str or type(path) is not str or not path.strip():
                            raise ValueError('Invalid voice entry')
            elif kind == 'show_portrait':
                from engine.portraits import check_ref as check_portrait_ref, PRESETS
                check_portrait_ref(p, c.get('portrait'))
                if c.get('preset') is not None and c['preset'] not in PRESETS:
                    raise ValueError('Invalid portrait preset')
            elif kind == 'hide_portrait':
                if c.get('char') != 'all' and c.get('char') not in (p.get('portraits') or {}):
                    raise ValueError('Invalid portrait character')
            elif kind == 'switch':
                if c['flag'] not in p['switches'] or c['operation'] not in ('on', 'off', 'toggle'):
                    raise ValueError('Invalid switch command')
            elif kind == 'variable':
                if c.get('var') not in p.get('variables', {}) or c.get('operation') not in ('set', 'add', 'sub'):
                    raise ValueError('Invalid variable command')
                if type(c.get('value', 0)) is not int or abs(c.get('value', 0)) > VAR_LIMIT:
                    raise ValueError('Invalid variable value')
            elif kind == 'self_switch':
                if c['flag'] not in ('A', 'B', 'C', 'D') or c['operation'] not in ('on', 'off', 'toggle'):
                    raise ValueError('Invalid local command')
            elif kind == 'transfer':
                if c['target'] not in p['maps']:
                    raise ValueError('Missing destination map')
                m = p['maps'][c['target']]
                if any((type(c[k]) is not int for k in ('tx', 'ty'))) or not (0 <= c['tx'] < m['width'] and 0 <= c['ty'] < m['height']) or c.get('direction', 0) not in range(4):
                    raise ValueError('Invalid destination')
            elif kind == 'sound':
                if not c.get('file'):
                    raise ValueError('Missing sound file')
                if type(c.get('volume', 100)) is not int or not 0 <= c.get('volume', 100) <= 100:
                    raise ValueError('Invalid sound volume')
            elif kind in ('show_image', 'show_video'):
                if not c.get('file'):
                    raise ValueError('Missing media file')
                if c.get('transition', 'fade') not in ('fade', 'none'):
                    raise ValueError('Invalid media transition')
                duration = c.get('duration', 0.5)
                if type(duration) not in (int, float) or not math.isfinite(duration) or not 0.05 <= duration <= 5:
                    raise ValueError('Invalid media duration')
            elif kind in ('give_item', 'take_item'):
                if c.get('item') not in p.get('items', {}):
                    raise ValueError('Missing item')
                if type(c.get('count', 1)) is not int or not 1 <= c.get('count', 1) <= 999:
                    raise ValueError('Invalid item count')
            elif kind in ('hide_image', 'and', 'hide_hero', 'show_hero'):
                pass
            elif kind == 'interactive':
                from engine.hotspots import check as check_scene
                check_scene(c, check_condition, commands, depth)
            elif kind == 'save_game':
                if c.get('mode', 'window') not in ('window', 'auto') or type(c.get('slot', 1)) is not int or not 1 <= c.get('slot', 1) <= 30:
                    raise ValueError('Invalid save command')
            elif kind == 'wait':
                if not seconds_ok(c.get('seconds', 1.0)):
                    raise ValueError('Invalid wait duration')
            elif kind in ('fade_out', 'fade_in'):
                if not seconds_ok(c.get('seconds', 0.5)):
                    raise ValueError('Invalid fade duration')
            elif kind not in ('comment', 'separator'):
                raise ValueError('Unknown command')
    from project.items_validation import check as check_items
    check_items(p)
    for item in p.get('items', {}).values():
        commands(item.get('on_use', []))
    from project.extra_validation import check
    check(p)
    from project.objects_validation import check as check_objects
    check_objects(p)
    for mid, m in p['maps'].items():
        for key in ('width', 'height', 'tile_size'):
            if type(m[key]) is not int or m[key] < 1:
                raise ValueError('Invalid map ' + mid)
        if len(m['spawn']) != 2 or any((type(v) not in (int, float) or not math.isfinite(v) for v in m['spawn'])):
            raise ValueError('Invalid spawn')
        seen = set()
        for e in m['events']:
            if not e['id'] or e['id'] in seen:
                raise ValueError('Duplicate event ID')
            seen.add(e['id'])
            if type(e['x']) is not int or type(e['y']) is not int or (not (0 <= e['x'] < m['width'] and 0 <= e['y'] < m['height'])):
                raise ValueError('Event outside map')
            ew = e.get('w', 1)
            eh = e.get('h', 1)
            ox = e.get('ox', 0)
            oy = e.get('oy', 0)
            if any((type(v) is not int for v in (ew, eh, ox, oy))) or ew < 1 or eh < 1 or ox < 0 or oy < 0 or ox >= ew or oy >= eh or (e['x'] - ox < 0) or (e['y'] - oy < 0) or (e['x'] - ox + ew > m['width']) or (e['y'] - oy + eh > m['height']):
                raise ValueError('Invalid event size')
            frame = e.get('grow')
            if frame is not None:
                if type(frame) is not list or len(frame) != 4 or any((type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 64 for v in frame)) or ew + frame[0] + frame[2] < 0.1 or (eh + frame[1] + frame[3] < 0.1):
                    raise ValueError('Invalid event frame')
            reach = e.get('reach')
            if reach is not None and (type(reach) not in (int, float) or not math.isfinite(reach) or not 0.1 <= reach <= 10):
                raise ValueError('Invalid event reach')
            for pg in e['pages']:
                check_condition(pg.get('condition', {}))
                key = pg['profile']
                if key != 'none':
                    if key not in p['profiles']:
                        raise ValueError('Missing profile: ' + key)
                    spec = p['profiles'][key]
                    count = spec['counts'][pg['direction']] if spec['kind'] == 'character' else spec['counts'][0]
                    if type(pg['frame']) is not int or not 0 <= pg['frame'] < count:
                        raise ValueError('Invalid frame')
                if pg['direction'] not in range(4) or pg['trigger'] not in ('action', 'touch'):
                    raise ValueError('Invalid page settings')
                commands(pg['commands'])
    return p
