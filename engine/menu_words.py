from project.translations import translate

WORDS = {
    'en': {
        'Новая игра': 'New game', 'Продолжить': 'Continue', 'Загрузить': 'Load', 'Сохранить': 'Save',
        'Настройки': 'Settings', 'В главное меню': 'Main menu', 'Выход': 'Exit', 'Пауза': 'Pause',
        'Предметы': 'Items', 'Удалить': 'Delete', 'Загрузка': 'Load game', 'Сохранение': 'Save game',
        'Звук…': 'Sound…', 'Экран…': 'Display…', 'Управление…': 'Controls…', 'Язык': 'Language',
        'Звук': 'Sound', 'Экран': 'Display', 'Управление': 'Controls', 'Назад': 'Back',
        'Разрешение': 'Resolution', 'Полный экран': 'Fullscreen', 'Счётчик кадров': 'FPS counter',
        'Лимит кадров': 'Frame limit', 'Вкл': 'On', 'Выкл': 'Off', 'Авто': 'Auto',
        'Общая громкость': 'Master volume', 'Музыка': 'Music', 'Звуки событий': 'Event sounds',
        'Интерфейс (меню)': 'Interface (menu)', 'Видео (отдельно)': 'Video (separate)',
        'Вверх': 'Up', 'Вниз': 'Down', 'Влево': 'Left', 'Вправо': 'Right', 'Действие': 'Interact',
        'Меню / назад': 'Menu / back', 'Инвентарь': 'Inventory',
        'Сбросить по умолчанию': 'Reset to default',
    },
    'uk': {
        'Новая игра': 'Нова гра', 'Продолжить': 'Продовжити', 'Загрузить': 'Завантажити', 'Сохранить': 'Зберегти',
        'Настройки': 'Налаштування', 'В главное меню': 'У головне меню', 'Выход': 'Вихід', 'Пауза': 'Пауза',
        'Предметы': 'Предмети', 'Удалить': 'Видалити', 'Загрузка': 'Завантаження', 'Сохранение': 'Збереження',
        'Звук…': 'Звук…', 'Экран…': 'Екран…', 'Управление…': 'Керування…', 'Язык': 'Мова',
        'Звук': 'Звук', 'Экран': 'Екран', 'Управление': 'Керування', 'Назад': 'Назад',
        'Разрешение': 'Роздільна здатність', 'Полный экран': 'Повний екран', 'Счётчик кадров': 'Лічильник кадрів',
        'Лимит кадров': 'Ліміт кадрів', 'Вкл': 'Увімк.', 'Выкл': 'Вимк.', 'Авто': 'Авто',
        'Общая громкость': 'Загальна гучність', 'Музыка': 'Музика', 'Звуки событий': 'Звуки подій',
        'Интерфейс (меню)': 'Інтерфейс (меню)', 'Видео (отдельно)': 'Відео (окремо)',
        'Вверх': 'Вгору', 'Вниз': 'Вниз', 'Влево': 'Ліворуч', 'Вправо': 'Праворуч', 'Действие': 'Дія',
        'Меню / назад': 'Меню / назад', 'Инвентарь': 'Інвентар',
        'Сбросить по умолчанию': 'Скинути до типових',
    },
}


def menu_text(project, language, text):
    if not language or not isinstance(text, str) or not text:
        return text
    result = translate(project, language, text)
    if result != text:
        return result
    return WORDS.get(language, {}).get(text, text)


import re as _re

WORDS['en'].update({
    'Пусто': 'Empty', 'Нет превью': 'No preview', 'Слот пуст': 'Slot is empty',
    'Использовать': 'Use', 'В инвентаре пока ничего нет.': 'Your inventory is empty.',
    'Этот предмет нельзя использовать': 'This item cannot be used',
    'Эта клавиша занята системой': 'This key is reserved by the system',
})
WORDS['uk'].update({
    'Пусто': 'Порожньо', 'Нет превью': 'Без перегляду', 'Слот пуст': 'Слот порожній',
    'Использовать': 'Використати', 'В инвентаре пока ничего нет.': 'В інвентарі поки нічого немає.',
    'Этот предмет нельзя использовать': 'Цей предмет не можна використати',
    'Эта клавиша занята системой': 'Ця клавіша зарезервована системою',
})

PATTERNS = [
    (_re.compile(r'^Сохранение (\d+) удалено$'), {'en': 'Save {0} deleted', 'uk': 'Збереження {0} видалено'}),
    (_re.compile(r'^Сохранено в слот (\d+)$'), {'en': 'Saved to slot {0}', 'uk': 'Збережено в слот {0}'}),
    (_re.compile(r'^Не удалось загрузить: (.*)$'), {'en': 'Failed to load: {0}', 'uk': 'Не вдалося завантажити: {0}'}),
    (_re.compile(r'^Не удалось сохранить: (.*)$'), {'en': 'Failed to save: {0}', 'uk': 'Не вдалося зберегти: {0}'}),
]


def menu_text(project, language, text):
    if not language or not isinstance(text, str) or not text:
        return text
    result = translate(project, language, text)
    if result != text:
        return result
    word = WORDS.get(language, {}).get(text)
    if word:
        return word
    for pattern, forms in PATTERNS:
        found = pattern.match(text)
        if found and language in forms:
            return forms[language].format(*found.groups())
    return text


import re as _re

WORDS['en'].update({'Можно использовать': 'Can be used', 'Использовать нельзя': 'Cannot be used'})
WORDS['uk'].update({'Можно использовать': 'Можна використати', 'Использовать нельзя': 'Не можна використати'})

_STOCK = _re.compile(r'^В наличии: (\d+)\. (.*)\.$')
_STOCK_FORMS = {'en': 'In stock: {0}. {1}.', 'uk': 'В наявності: {0}. {1}.'}


def menu_text(project, language, text):
    if not language or not isinstance(text, str) or not text:
        return text
    result = translate(project, language, text)
    if result != text:
        return result
    word = WORDS.get(language, {}).get(text)
    if word:
        return word
    stock = _STOCK.match(text)
    if stock and language in _STOCK_FORMS:
        return _STOCK_FORMS[language].format(stock.group(1), menu_text(project, language, stock.group(2)))
    for pattern, forms in PATTERNS:
        found = pattern.match(text)
        if found and language in forms:
            return forms[language].format(*found.groups())
    return text



def _builtin(language, text):
    if language == 'ru':
        return text
    word = WORDS.get(language, {}).get(text)
    if word:
        return word
    stock = _STOCK.match(text)
    if stock and language in _STOCK_FORMS:
        hint = _builtin(language, stock.group(2))
        return _STOCK_FORMS[language].format(stock.group(1), hint if hint is not None else stock.group(2))
    for pattern, forms in PATTERNS:
        found = pattern.match(text)
        if found and language in forms:
            return forms[language].format(*found.groups())
    return None


def menu_text(project, language, text):
    if not language or not isinstance(text, str) or not text:
        return text
    main = (project.get('main_language') if isinstance(project, dict) else None) or 'ru'
    base = text
    if main != 'ru':
        found = _builtin(main, text)
        if found is not None:
            base = found
    if language == main:
        return base
    result = translate(project, language, base)
    if result != base:
        return result
    if language == 'ru':
        return text
    found = _builtin(language, text)
    return found if found is not None else base
