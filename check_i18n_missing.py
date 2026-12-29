import ast
import gettext
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LANG = 'en'
CYR = set('абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ')

catalog = gettext.translation('rpg', str(ROOT / 'assets' / 'locales'), [LANG])._catalog
missing = []
total = 0
for path in sorted(ROOT.rglob('*.py')):
    rel = path.relative_to(ROOT)
    parts = rel.parts
    if any(p.startswith(('_', '.')) for p in parts) or parts[0] in ('tests', 'tools') or rel.name.startswith('apply_patch_'):
        continue
    try:
        tree = ast.parse(path.read_text(encoding='utf-8'))
    except (SyntaxError, UnicodeDecodeError):
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == '_' and node.args:
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and any(c in CYR for c in arg.value):
                total += 1
                got = catalog.get(arg.value)
                if not got or got == arg.value:
                    missing.append((str(rel).replace('\\', '/'), node.lineno, arg.value))

out = ROOT / '_i18n_missing_en.txt'
with open(str(out), 'w', encoding='utf-8') as f:
    for rel, line, text in missing:
        f.write('%s:%d | %s\n' % (rel, line, text))

print('Каталог en: строк', len(catalog))
print('Строк в _(): %d, без английского перевода: %d' % (total, len(missing)))
for rel, n in Counter(m[0] for m in missing).most_common(25):
    print('%5d  %s' % (n, rel))
print('Список записан в', out)