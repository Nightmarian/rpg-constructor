"""Переводы интерфейса (gettext). Исходный язык строк в коде: русский.

Каталоги: assets/locales/<язык>/LC_MESSAGES/rpg.mo. Нет каталога: строки остаются как в коде.
Совместимо с Python 3.8 (Windows 7).
"""
import gettext
import os
from pathlib import Path

SOURCE = 'ru'
DOMAIN = 'rpg'
LANGUAGES = ('ru', 'uk', 'en')
LANGUAGE_TITLES = (('auto', 'Как в системе / System'), ('ru', 'Русский'), ('uk', 'Українська'), ('en', 'English'))
LANG_IDS = {0x19: 'ru', 0x22: 'uk', 0x09: 'en'}
LANG_NAMES = {'russian': 'ru', 'ukrainian': 'uk', 'english': 'en'}

_state = dict(language=SOURCE, translation=None)


def language_from_langid(langid):
    """Windows LANGID (например 0x0419) -> ru, uk или en (всё остальное en)."""
    return LANG_IDS.get(int(langid) & 0x3FF, 'en')


def language_from_locale_name(name):
    """ru_RU, uk-UA, Russian_Russia ... -> ru, uk или en."""
    if not name:
        return 'en'
    code = str(name).replace('-', '_').split('_')[0].split('.')[0].lower()
    code = LANG_NAMES.get(code, code)
    return code if code in LANGUAGES else 'en'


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
    if preferred in LANGUAGES:
        return preferred
    system = system or system_language()
    return system if system in LANGUAGES else 'en'


def setup(root, preferred='auto', log=None, system=None):
    """Выбирает язык и загружает каталог. Ошибки не мешают запуску: останется исходный текст."""
    language = choose_language(preferred, system)
    translation = None
    try:
        translation = gettext.translation(DOMAIN, localedir=str(Path(root) / 'assets' / 'locales'), languages=[language])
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
