import hashlib
import re

MAIN = 'ru'
HOLDER = re.compile(r'\{[A-Za-z]+_\d+\}')


def key(text):
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:8]


def _add(found, text):
    if isinstance(text, str) and text.strip():
        found.setdefault(key(text), text)


def _walk(node, found):
    if isinstance(node, dict):
        kind = node.get('type')
        if kind == 'text':
            _add(found, node.get('name'))
            _add(found, node.get('text'))
        elif kind == 'choice':
            _add(found, node.get('name'))
            _add(found, node.get('text'))
            for option in node.get('options') or []:
                if isinstance(option, dict):
                    _add(found, option.get('label'))
        for value in node.values():
            _walk(value, found)
    elif isinstance(node, list):
        for value in node:
            _walk(value, found)


def collect(project):
    """Все тексты игры: код -> исходный русский текст (без повторов)."""
    found = {}
    _walk({k: v for k, v in project.items() if k != 'translations'}, found)
    for item in (project.get('items') or {}).values():
        if isinstance(item, dict):
            _add(found, item.get('name'))
            _add(found, item.get('description'))
    menu = project.get('menu')
    if isinstance(menu, dict):
        for name in ('title', 'pause_head'):
            block = menu.get(name)
            if isinstance(block, dict):
                _add(found, block.get('text'))
        for buttons in (menu.get('screens') or {}).values():
            for button in buttons or []:
                if isinstance(button, dict):
                    _add(found, button.get('text'))
        for labels in (menu.get('labels') or {}).values():
            for label in labels or []:
                if isinstance(label, dict):
                    _add(found, label.get('text'))
        for table in (menu.get('overrides') or {}).values():
            for override in (table or {}).values():
                if isinstance(override, dict):
                    _add(found, override.get('text'))
    try:
        from engine.menu_words import WORDS
        main = project.get('main_language') or 'ru'
        mapping = WORDS.get(main, {}) if main != 'ru' else {}
        for words in WORDS.values():
            for word in words:
                _add(found, mapping.get(word, word))
    except Exception:
        pass
    return found


def holders(text):
    return sorted(HOLDER.findall(text))


def holders_ok(source, translated):
    return holders(source) == holders(translated)


def tables(project):
    data = project.get('translations')
    return data if isinstance(data, dict) else {}


def translate(project, language, text):
    if not language or not isinstance(text, str) or not text:
        return text
    table = tables(project).get(language)
    if not isinstance(table, dict) or not table:
        return text
    value = table.get(key(text))
    return value if isinstance(value, str) and value.strip() else text


def available(project):
    return [lang for lang, table in tables(project).items() if isinstance(table, dict) and table]


def choose(project, preferred='auto', system=None):
    """Язык игры: выбор игрока, иначе язык системы, иначе основной язык проекта."""
    main = project.get('main_language') or MAIN
    have = available(project)
    if preferred == main or preferred in have:
        return preferred
    if system is None:
        try:
            from support.i18n import system_language
            system = system_language()
        except Exception:
            system = main
    if system == main or system in have:
        return system
    return main


def status(project, language):
    found = collect(project)
    table = tables(project).get(language)
    table = table if isinstance(table, dict) else {}
    done = sum(1 for code in found if str(table.get(code, '')).strip())
    outdated = sum(1 for code in table if code not in found)
    return done, len(found), outdated


def editing_language(project, mine):
    main = project.get('main_language') or MAIN
    return mine if mine and mine != main else None


def store(project, language, original, value):
    data = project.get('translations')
    if not isinstance(data, dict):
        data = project['translations'] = {}
    table = data.get(language)
    if not isinstance(table, dict):
        table = data[language] = {}
    if isinstance(value, str) and value.strip() and value != original:
        table[key(original)] = value
    else:
        table.pop(key(original), None)
