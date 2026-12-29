import json
from editor.theme_colors import PALETTES

THEMES = tuple(PALETTES)
MUSIC_DEFAULT = dict(on=False, volume=30, track='', repeat=False)


def _read(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _write(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def load_theme(path):
    value = _read(path).get('theme', 'light')
    return value if value in THEMES else 'light'


def save_theme(path, value):
    if value not in THEMES:
        raise ValueError('Unknown theme')
    data = _read(path)
    data['theme'] = value
    _write(path, data)


def load_music(path):
    raw = _read(path).get('music')
    result = dict(MUSIC_DEFAULT)
    if isinstance(raw, dict):
        if isinstance(raw.get('on'), bool):
            result['on'] = raw['on']
        if type(raw.get('volume')) in (int, float):
            result['volume'] = max(0, min(100, int(raw['volume'])))
        if isinstance(raw.get('track'), str):
            result['track'] = raw['track'][:200]
        if isinstance(raw.get('repeat'), bool):
            result['repeat'] = raw['repeat']
    return result


def save_music(path, **values):
    data = _read(path)
    current = load_music(path)
    current.update({k: v for k, v in values.items() if k in MUSIC_DEFAULT})
    data['music'] = load_music_from(current)
    _write(path, data)


def load_music_from(values):
    result = dict(MUSIC_DEFAULT)
    result['on'] = bool(values.get('on', False))
    result['volume'] = max(0, min(100, int(values.get('volume', 30))))
    result['track'] = str(values.get('track', ''))[:200]
    result['repeat'] = bool(values.get('repeat', False))
    return result


LANGUAGE_CHOICES = ('auto', 'ru', 'uk', 'en')


def load_language(path):
    value = _read(path).get('language', 'auto')
    return value if value in _choices() else 'auto'


def save_language(path, value):
    if value not in _choices():
        raise ValueError('Unknown language')
    data = _read(path)
    data['language'] = value
    _write(path, data)


def _choices():
    from support.i18n import known_languages
    return ('auto',) + tuple(known_languages())
