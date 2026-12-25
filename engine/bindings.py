ACTIONS = [('up', 'Вверх'), ('down', 'Вниз'), ('left', 'Влево'), ('right', 'Вправо'), ('interact', 'Действие'), ('pause', 'Меню / назад'), ('inventory', 'Инвентарь')]
CANON = {'up': 'Up', 'down': 'Down', 'left': 'Left', 'right': 'Right', 'interact': 'space', 'pause': 'Escape', 'inventory': 'inventory'}
DEFAULTS = {'up': ['Up', 'w'], 'down': ['Down', 's'], 'left': ['Left', 'a'], 'right': ['Right', 'd'], 'interact': ['space', 'Return'], 'pause': ['Escape', ''], 'inventory': ['i', '']}
RESERVED = ('f3', 'f8', 'f11')
NAMES = {'Up': 'Вверх', 'Down': 'Вниз', 'Left': 'Влево', 'Right': 'Вправо', 'space': 'Пробел', 'Return': 'Enter', 'Escape': 'Esc', 'Delete': 'Del', 'tab': 'Tab', 'backspace': 'Backspace', 'left shift': 'Shift', 'right shift': 'Shift', 'left ctrl': 'Ctrl', 'right ctrl': 'Ctrl'}
DEFAULT_KEYS = {key for keys in DEFAULTS.values() for key in keys if key}


def label(key):
    if not key:
        return '—'
    if key in NAMES:
        return NAMES[key]
    return key.upper() if len(key) <= 2 else key.capitalize()


class Bindings:

    def __init__(self, data=None):
        self.data = {action: list(keys) for action, keys in DEFAULTS.items()}
        if isinstance(data, dict):
            for action in self.data:
                keys = data.get(action)
                if isinstance(keys, list) and len(keys) == 2 and all(isinstance(k, str) and len(k) <= 30 for k in keys):
                    self.data[action] = list(keys)
        self.rebuild()

    def rebuild(self):
        self.inverse = {}
        for action, keys in self.data.items():
            for key in keys:
                if key and key not in self.inverse:
                    self.inverse[key] = action

    def translate(self, raw):
        action = self.inverse.get(raw)
        if action:
            return CANON[action]
        if raw in DEFAULT_KEYS:
            return None
        return raw

    def assign(self, action, slot, key):
        for keys in self.data.values():
            for i, value in enumerate(keys):
                if value == key:
                    keys[i] = ''
        self.data[action][slot] = key
        self.rebuild()

    def reset(self):
        self.data = {action: list(keys) for action, keys in DEFAULTS.items()}
        self.rebuild()

    def labels(self):
        return {action: (label(keys[0]), label(keys[1])) for action, keys in self.data.items()}
