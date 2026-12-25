import copy
import math
import re

SCREENS = ('title', 'pause')
ALL_SCREENS = ('title', 'pause', 'slots', 'items', 'settings', 'audio', 'video', 'keys')
OVERRIDE_KEYS = ('text', 'x', 'y', 'w', 'h', 'size', 'color', 'image', 'image_hover', 'visible')
BUTTONS = {
    'title': [('new', 'Новая игра'), ('continue', 'Продолжить'), ('load', 'Загрузить'), ('settings', 'Настройки'), ('exit', 'Выход')],
    'pause': [('resume', 'Продолжить'), ('items', 'Предметы'), ('save', 'Сохранить'), ('load', 'Загрузить'), ('settings', 'Настройки'), ('title', 'В главное меню'), ('exit', 'Выход')],
}
SLOT_COUNT = 30
COLOR = re.compile(r'^#[0-9a-fA-F]{6}$')
FITS = ('auto', 'fit', 'cover', 'stretch')
EFFECTS = ('none', 'fade', 'flash', 'noise')


def stack(screen):
    items = BUTTONS[screen]
    first = 0.42 if screen == 'title' else 0.26
    step = 0.10
    return [dict(id=key, text=text, x=0.5, y=round(first + i * step, 4), w=0.3, h=0.085, image='', image_hover='', visible=True) for i, (key, text) in enumerate(items)]


def default_menu():
    return {
        'enabled': False,
        'allow_save': True,
        'title': {'text': 'Моя игра', 'x': 0.5, 'y': 0.2, 'size': 64, 'color': '#ffffff', 'visible': True},
        'pause_head': {'text': 'Пауза', 'x': 0.5, 'y': 0.2, 'size': 48, 'color': '#ffffff', 'visible': True},
        'labels': {name: [] for name in ('title', 'pause', 'slots', 'items', 'settings', 'audio', 'video', 'keys')},
        'overrides': {},
        'transition': {'effect': 'fade', 'duration': 1.0, 'color': '#000000'},
        'pause_title': 'Пауза',
        'font': '',
        'text_style': {'outline': 0, 'outline_color': '#000000', 'shadow': 0, 'shadow_blur': 0, 'shadow_color': '#000000', 'shadow_opacity': 0.6},
        'title_style': {'outline': 0, 'outline_color': '#000000', 'shadow': 0, 'shadow_blur': 0, 'shadow_color': '#000000', 'shadow_opacity': 0.6},
        'music': '',
        'music_pause': '',
        'background': {'file': '', 'color': '#1c2230', 'fit': 'auto'},
        'pause_dim': 0.55,
        'font_size': 30,
        'colors': {'text': '#e8ecf4', 'text_hover': '#10243e', 'button': '#2b3342', 'button_hover': '#ffd35e', 'border': '#6a7a99', 'disabled': '#7b8394'},
        'button_style': {'radius': 14, 'border': 2, 'opacity': 0.92},
        'sounds': {'hover': '', 'click': '', 'back': '', 'load': '', 'save': ''},
        'cursor': {'file': '', 'hotspot': [0, 0], 'scale': 1.0},
        'screens': {'title': stack('title'), 'pause': stack('pause')},
    }


def merge(target, default):
    for key, value in default.items():
        if key not in target:
            target[key] = copy.deepcopy(value)
        elif isinstance(value, dict) and isinstance(target[key], dict):
            merge(target[key], value)
    return target


_done = {'menu': None}


def ensure(project):
    menu = project.get('menu')
    if menu is not None and menu is _done['menu']:
        return menu
    if isinstance(menu, dict) and 'pause_head' not in menu:
        t = menu.get('title') if isinstance(menu.get('title'), dict) else {}
        menu['pause_head'] = dict(text=menu.get('pause_title', 'Пауза'), x=t.get('x', 0.5), y=t.get('y', 0.2), size=max(16, round(t.get('size', 64) * 0.75)), color=t.get('color', '#ffffff'), visible=t.get('visible', True))
    if not isinstance(menu, dict):
        menu = project['menu'] = default_menu()
    merge(menu, {k: v for k, v in default_menu().items() if k != 'screens'})
    screens = menu.setdefault('screens', {})
    for screen in SCREENS:
        current = screens.get(screen)
        if not isinstance(current, list):
            current = screens[screen] = []
        known = {b.get('id'): b for b in current if isinstance(b, dict)}
        base = stack(screen)
        if set(known) != {b['id'] for b in base}:
            fresh = []
            for b in base:
                old = known.get(b['id'])
                if old:
                    b = dict(b, text=old.get('text', b['text']), image=old.get('image', ''), image_hover=old.get('image_hover', ''), visible=old.get('visible', True))
                fresh.append(b)
            screens[screen] = fresh
            continue
        screens[screen] = [merge(known[b['id']], b) for b in base]
    _done['menu'] = menu
    return menu


def number(v, lo, hi):
    return type(v) in (int, float) and math.isfinite(v) and lo <= v <= hi


def text_ok(v, limit=120):
    return isinstance(v, str) and len(v) <= limit


def check(menu):
    if not isinstance(menu, dict):
        raise ValueError('Invalid menu')
    if type(menu.get('enabled', False)) is not bool or type(menu.get('allow_save', True)) is not bool:
        raise ValueError('Invalid menu switch')
    title = menu.get('title', {})
    if not text_ok(title.get('text', '')) or not number(title.get('x', 0.5), -1, 2) or not number(title.get('y', 0.2), -1, 2) or not number(title.get('size', 64), 8, 400) or not COLOR.match(str(title.get('color', '#ffffff'))):
        raise ValueError('Invalid menu title')
    for name in ('text_style', 'title_style'):
        st = menu.get(name, {})
        if not number(st.get('outline', 0), 0, 30) or not number(st.get('shadow', 0), 0, 60) or not number(st.get('shadow_blur', 0), 0, 40) or not number(st.get('shadow_opacity', 0.6), 0, 1) or not COLOR.match(str(st.get('outline_color', '#000000'))) or not COLOR.match(str(st.get('shadow_color', '#000000'))):
            raise ValueError('Invalid text style: ' + name)
    head = menu.get('pause_head', {})
    if not text_ok(head.get('text', ''), 300) or not number(head.get('x', 0.5), -1, 2) or not number(head.get('y', 0.2), -1, 2) or not number(head.get('size', 48), 6, 400) or not COLOR.match(str(head.get('color', '#ffffff'))) or type(head.get('visible', True)) is not bool:
        raise ValueError('Invalid pause heading')
    for screen, table in menu.get('overrides', {}).items():
        if screen not in ALL_SCREENS or not isinstance(table, dict):
            raise ValueError('Invalid menu overrides')
        for key, ov in table.items():
            if not text_ok(key, 40) or not isinstance(ov, dict):
                raise ValueError('Invalid override')
            for name, value in ov.items():
                if name not in OVERRIDE_KEYS:
                    raise ValueError('Invalid override field')
                if name in ('text', 'image', 'image_hover') and not text_ok(value, 1000):
                    raise ValueError('Invalid override text')
                if name == 'color' and not COLOR.match(str(value)):
                    raise ValueError('Invalid override color')
                if name == 'visible' and type(value) is not bool:
                    raise ValueError('Invalid override flag')
                if name in ('x', 'y', 'w', 'h', 'size') and not number(value, -1, 400):
                    raise ValueError('Invalid override number')
    fx = menu.get('transition', {})
    if fx.get('effect', 'fade') not in EFFECTS or not number(fx.get('duration', 1.0), 0, 10) or not COLOR.match(str(fx.get('color', '#000000'))):
        raise ValueError('Invalid transition')
    if type(title.get('visible', True)) is not bool:
        raise ValueError('Invalid title flag')
    for screen, items in menu.get('labels', {}).items():
        if screen not in ALL_SCREENS or not isinstance(items, list) or len(items) > 60:
            raise ValueError('Invalid menu labels')
        for item in items:
            if not isinstance(item, dict) or not text_ok(item.get('text', ''), 300) or not number(item.get('x', 0.5), -1, 2) or not number(item.get('y', 0.5), -1, 2) or not number(item.get('size', 24), 6, 400) or not COLOR.match(str(item.get('color', '#ffffff'))) or type(item.get('visible', True)) is not bool:
                raise ValueError('Invalid menu label')
    if not text_ok(menu.get('music', ''), 1000) or not text_ok(menu.get('music_pause', ''), 1000) or not text_ok(menu.get('font', ''), 1000) or not text_ok(menu.get('pause_title', '')):
        raise ValueError('Invalid pause title')
    bg = menu.get('background', {})
    if not text_ok(bg.get('file', ''), 1000) or not COLOR.match(str(bg.get('color', '#000000'))) or bg.get('fit', 'auto') not in FITS:
        raise ValueError('Invalid menu background')
    if not number(menu.get('pause_dim', 0.55), 0, 1) or not number(menu.get('font_size', 30), 6, 200):
        raise ValueError('Invalid menu numbers')
    for key, value in menu.get('colors', {}).items():
        if not COLOR.match(str(value)):
            raise ValueError('Invalid menu color: ' + key)
    style = menu.get('button_style', {})
    if not number(style.get('radius', 14), 0, 200) or not number(style.get('border', 2), 0, 40) or not number(style.get('opacity', 0.92), 0, 1):
        raise ValueError('Invalid button style')
    for key, value in menu.get('sounds', {}).items():
        if not text_ok(value, 1000):
            raise ValueError('Invalid menu sound: ' + key)
    cursor = menu.get('cursor', {})
    hot = cursor.get('hotspot', [0, 0])
    if not text_ok(cursor.get('file', ''), 1000) or not isinstance(hot, list) or len(hot) != 2 or not all(number(v, -2000, 2000) for v in hot) or not number(cursor.get('scale', 1.0), 0.1, 8):
        raise ValueError('Invalid menu cursor')
    for screen in SCREENS:
        items = menu.get('screens', {}).get(screen)
        if items is None:
            continue
        if not isinstance(items, list) or not {b.get('id') for b in items} <= {key for key, _ in BUTTONS[screen]}:
            raise ValueError('Invalid menu buttons: ' + screen)
        for b in items:
            if not text_ok(b.get('text', ''), 60) or not number(b.get('x', 0.5), -0.5, 1.5) or not number(b.get('y', 0.5), -0.5, 1.5) or not number(b.get('w', 0.3), 0.02, 2) or not number(b.get('h', 0.08), 0.02, 2):
                raise ValueError('Invalid menu button')
            if not text_ok(b.get('image', ''), 1000) or not text_ok(b.get('image_hover', ''), 1000) or type(b.get('visible', True)) is not bool:
                raise ValueError('Invalid menu button media')
