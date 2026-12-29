"""Переводы интерфейса (gettext). Исходный язык строк в коде: русский.

Каталоги: assets/locales/<язык>/LC_MESSAGES/rpg.mo. Нет каталога: строки остаются как в коде.
Совместимо с Python 3.8 (Windows 7).
"""
import gettext
import os
import re
from pathlib import Path

SOURCE = 'ru'
DOMAIN = 'rpg'
LANGUAGES = ('ru', 'uk', 'en')
LANGUAGE_TITLES = (('auto', 'Как в системе / System'), ('ru', 'Русский'), ('uk', 'Українська'), ('en', 'English'))
LANG_IDS = {0x19: 'ru', 0x22: 'uk', 0x09: 'en', 0x07: 'de', 0x0C: 'fr', 0x0A: 'es', 0x10: 'it', 0x16: 'pt', 0x15: 'pl', 0x05: 'cs', 0x1F: 'tr', 0x13: 'nl', 0x1D: 'sv', 0x11: 'ja', 0x04: 'zh', 0x12: 'ko', 0x23: 'be', 0x3F: 'kk'}
LANG_NAMES = {'russian': 'ru', 'ukrainian': 'uk', 'english': 'en', 'german': 'de', 'french': 'fr', 'spanish': 'es', 'italian': 'it', 'polish': 'pl'}

_state = dict(language=SOURCE, translation=None)


def language_from_langid(langid):
    """Windows LANGID (например 0x0419) -> ru, uk или en (всё остальное en)."""
    code = LANG_IDS.get(int(langid) & 0x3FF)
    return code if code in known_languages() else 'en'


def language_from_locale_name(name):
    """ru_RU, uk-UA, Russian_Russia ... -> ru, uk или en."""
    if not name:
        return 'en'
    code = str(name).replace('-', '_').split('_')[0].split('.')[0].lower()
    code = LANG_NAMES.get(code, code)
    return code if code in known_languages() else 'en'


def system_language():
    if os.name == 'nt':
        try:
            import ctypes
            return language_from_langid(ctypes.windll.kernel32.GetUserDefaultUILanguage())
        except Exception:
            return 'en'
    for key in ('LC_ALL', 'LC_MESSAGES', 'LANG'):
        if os.environ.get(key):
            return language_from_locale_name(os.environ[key])
    try:
        import locale
        return language_from_locale_name(locale.getlocale()[0])
    except Exception:
        return 'en'


def choose_language(preferred='auto', system=None):
    if preferred in known_languages():
        return preferred
    system = system or system_language()
    return system if system in known_languages() else 'en'


def setup(root, preferred='auto', log=None, system=None):
    """Выбирает язык и загружает каталог. Ошибки не мешают запуску: останется исходный текст.

    Для разработчика: переменные среды RPG_LANG (например qq - псевдоязык) и RPG_LOCALEDIR (папка каталогов)
    перекрывают настройку; в обычной работе они не задаются.
    """
    _state['root'] = root
    forced = os.environ.get('RPG_LANG', '')
    language = forced if re.fullmatch('[a-z]{2,3}', forced) else choose_language(preferred, system)
    folder = os.environ.get('RPG_LOCALEDIR') or str(Path(root) / 'assets' / 'locales')
    translation = None
    try:
        translation = gettext.translation(DOMAIN, localedir=folder, languages=[language])
    except OSError:
        if log is not None and language != SOURCE:
            log.info('No translation catalog for %s', language)
    except Exception:
        if log is not None:
            log.exception('Cannot load translation catalog for %s', language)
    _state.update(language=language, translation=translation)
    return language


def current_language():
    return _state['language']


def _(text):
    translation = _state['translation']
    return translation.gettext(text) if translation is not None else text


def ngettext(one, many, n):
    translation = _state['translation']
    if translation is not None:
        return translation.ngettext(one, many, n)
    return one if n == 1 else many


def pgettext(context, text):
    translation = _state['translation']
    return translation.pgettext(context, text) if translation is not None else text



NATIVE_NAMES = {
    'be': 'Беларуская', 'kk': 'Қазақша', 'de': 'Deutsch', 'fr': 'Français', 'es': 'Español',
    'it': 'Italiano', 'pt': 'Português', 'pl': 'Polski', 'cs': 'Čeština', 'tr': 'Türkçe',
    'nl': 'Nederlands', 'sv': 'Svenska', 'ja': '日本語', 'zh': '中文', 'ko': '한국어',
}


def installed(root=None):
    base = os.environ.get('RPG_LOCALEDIR') or str(Path(root or _state.get('root') or Path(__file__).resolve().parents[1]) / 'assets' / 'locales')
    found = []
    try:
        for folder in sorted(Path(base).iterdir()):
            if re.fullmatch('[a-z]{2,3}', folder.name) and (folder / 'LC_MESSAGES' / (DOMAIN + '.mo')).is_file():
                found.append(folder.name)
    except OSError:
        pass
    return found


def known_languages():
    result = list(LANGUAGES)
    for code in installed():
        if code not in result:
            result.append(code)
    return tuple(result)


def language_titles():
    names = dict(LANGUAGE_TITLES)
    result = [('auto', names['auto'])]
    for code in known_languages():
        result.append((code, names.get(code) or NATIVE_NAMES.get(code) or code.upper()))
    return tuple(result)
