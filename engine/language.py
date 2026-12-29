import os
from project.translations import choose

LANGUAGES = (('auto', 'Авто'), ('ru', 'Русский'), ('en', 'English'), ('uk', 'Українська'))
FILE = 'language.txt'


def folder():
    try:
        from engine import saves
        return saves.PLAYER.get('folder')
    except Exception:
        return None


def title(code):
    return dict(LANGUAGES).get(code, LANGUAGES[0][1])


def read():
    path = folder()
    if path:
        try:
            with open(os.path.join(str(path), FILE), encoding='utf-8') as handle:
                code = handle.read().strip()
            if code in dict(LANGUAGES):
                return code
        except OSError:
            pass
    return 'auto'


def write(code):
    path = folder()
    if not path:
        return
    try:
        os.makedirs(str(path), exist_ok=True)
        with open(os.path.join(str(path), FILE), 'w', encoding='utf-8') as handle:
            handle.write(code)
    except OSError:
        pass


def apply(world, project, code):
    language = resolve(project, code)
    world.language = language
    set_current(language)
    type(world).default_language = language
    return language


import re as _re

CURRENT = None
_TAIL = _re.compile(r'^(.*?)(\s+\W*\d+\s*/\s*\d+\W*)$')


def set_current(code):
    global CURRENT
    CURRENT = code


def localize(view, items, heading, notice, labels):
    code = CURRENT
    project = getattr(view, 'project', None)
    if not code or project is None:
        return items, heading, notice, labels
    from engine.menu_words import menu_text

    def tr(text):
        if not isinstance(text, str) or not text:
            return text
        found = _TAIL.match(text)
        if found:
            return menu_text(project, code, found.group(1)) + found.group(2)
        return menu_text(project, code, text)

    def copy(entry, fields):
        if not isinstance(entry, dict):
            return entry
        entry = dict(entry)
        for field in fields:
            if isinstance(entry.get(field), str):
                entry[field] = tr(entry[field])
        return entry

    items = [copy(item, ('text', 'value', 'sub', 'body', 'extra')) for item in items or []]
    heading = copy(heading, ('text',)) if heading else heading
    labels = [copy(item, ('text',)) for item in labels] if labels else labels
    return items, heading, tr(notice), labels


def resolve(project, code):
    if code in dict(LANGUAGES) and code != 'auto':
        return code
    return choose(project, code)



def font_for(project):
    fonts = project.get('fonts') if isinstance(project, dict) else None
    if CURRENT and isinstance(fonts, dict):
        path = fonts.get(CURRENT)
        if isinstance(path, str) and path and os.path.isfile(path):
            return path
    return None



_PAGE = _re.compile(r'^(.*?)(\s+\((?:[^\W\d_]+\.?\s*)?\d+\s*/\s*\d+\))$')
_NUM = _re.compile(r'^(\d+)\.\s+(.+)$')
_PAGE_WORD = {'en': 'p.', 'uk': 'стор.'}


def _tr(project, code, text):
    from engine.menu_words import menu_text
    if not isinstance(text, str) or not text:
        return text
    whole = menu_text(project, code, text)
    if whole != text:
        return whole
    found = _PAGE.match(text)
    if found:
        tail = found.group(2)
        if code in _PAGE_WORD:
            tail = tail.replace('стр.', _PAGE_WORD[code])
        return menu_text(project, code, found.group(1)) + tail
    found = _TAIL.match(text)
    if found:
        return menu_text(project, code, found.group(1)) + found.group(2)
    found = _NUM.match(text)
    if found:
        return found.group(1) + '. ' + menu_text(project, code, found.group(2))
    return text


def word(project, text):
    if not CURRENT or project is None:
        return text
    return _tr(project, CURRENT, text)


def localize(view, items, heading, notice, labels):
    code = CURRENT
    project = getattr(view, 'project', None)
    if project is not None and not code:
        main = project.get('main_language') or 'ru'
        code = main if main != 'ru' else None
    if not code or project is None:
        return items, heading, notice, labels

    def copy(entry, fields):
        if not isinstance(entry, dict):
            return entry
        entry = dict(entry)
        for field in fields:
            if isinstance(entry.get(field), str):
                entry[field] = _tr(project, code, entry[field])
        return entry

    items = [copy(item, ('text', 'value', 'sub', 'body', 'extra')) for item in items or []]
    heading = copy(heading, ('text',)) if heading else heading
    labels = [copy(item, ('text',)) for item in labels] if labels else labels
    return items, heading, _tr(project, code, notice), labels



NAMES = {
    'ru': 'Русский', 'en': 'English', 'uk': 'Українська', 'be': 'Беларуская', 'kk': 'Қазақша',
    'de': 'Deutsch', 'fr': 'Français', 'es': 'Español', 'it': 'Italiano', 'pt': 'Português',
    'pl': 'Polski', 'cs': 'Čeština', 'tr': 'Türkçe', 'nl': 'Nederlands', 'sv': 'Svenska',
    'ja': '日本語', 'zh': '中文', 'ko': '한국어',
}
_CODE = _re.compile(r'^[a-z]{2,3}(-[a-z0-9]{2,8})?$')


def title(code):
    if code == 'auto':
        return 'Авто'
    return NAMES.get(code) or str(code).upper()


def read():
    path = folder()
    if path:
        try:
            with open(os.path.join(str(path), FILE), encoding='utf-8') as handle:
                code = handle.read().strip().lower()
            if code == 'auto' or _CODE.match(code):
                return code
        except OSError:
            pass
    return 'auto'


def resolve(project, code):
    if code and code != 'auto' and _CODE.match(code):
        return code
    return choose(project, code)


def choices(project):
    from engine.menu_words import WORDS
    data = project if isinstance(project, dict) else {}
    main = data.get('main_language') or 'ru'
    tables = data.get('translations')
    tables = tables if isinstance(tables, dict) else {}
    codes = []
    for code in list(WORDS) + list(tables):
        if code == main or code in codes:
            continue
        table = tables.get(code)
        if code in WORDS or (isinstance(table, dict) and any(str(v).strip() for v in table.values())):
            codes.append(code)
    return [('auto', title('auto')), (main, title(main))] + [(code, title(code)) for code in codes]
