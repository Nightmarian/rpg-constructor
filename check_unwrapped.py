import ast
from itertools import islice
from pathlib import Path

CYR = set('абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ')
FUNCS = ('_', 'ngettext', 'pgettext')
FILES = ('editor/menu_ui.py', 'project/menu_config.py', 'engine/menu_words.py')

for name in FILES:
    path = Path(name)
    tree = ast.parse(path.read_text(encoding='utf-8'))
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCS:
            for inner in ast.walk(node):
                skip.add(id(inner))
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            skip.add(id(node.value))
    print('==', name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip and any(c in CYR for c in node.value):
            text = ''.join(islice(node.value.replace('\n', ' '), 90))
            print(node.lineno, '|', text)