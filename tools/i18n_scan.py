"""Сканер русских строк (только чтение, исходники не меняет).

python tools/i18n_scan.py          - сводка в консоль + _i18n_report.txt и _i18n_strings.tsv в корне проекта
Категории: ui (подписи, сообщения), log (журнал), raise (тексты ошибок), fstring (f-строки),
compare / subscript / dict_key (русский текст используется как идентификатор - опасные места),
other (списки, таблицы, данные). Docstring и комментарии не считаются.
Совместимо с Python 3.8.
"""
import ast
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

CYR = re.compile('[А-Яа-яЁёІіЇїЄєҐґ]')
SKIP_DIRS = {'tests', 'build', 'dist', 'venv', 'site-packages', '__pycache__'}
LOG_METHODS = {'debug', 'info', 'warning', 'error', 'exception', 'critical', 'log'}
UI_CALLS = {'showinfo', 'showerror', 'showwarning', 'askyesno', 'askokcancel', 'askretrycancel', 'askquestion', 'title', 'add_command', 'add_checkbutton', 'add_radiobutton', 'add_cascade', 'Label', 'Button', 'Checkbutton', 'Radiobutton', 'LabelFrame', 'Labelframe', 'set', 'insert', 'heading'}
UI_KEYWORDS = {'text', 'label', 'title', 'message', 'placeholder', 'prompt'}
RISKY = ('compare', 'subscript', 'dict_key')
CATEGORIES = ('ui', 'log', 'raise', 'fstring', 'compare', 'subscript', 'dict_key', 'other')


def call_name(call):
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return ''


def is_log(call):
    func = call.func
    if not (isinstance(func, ast.Attribute) and func.attr in LOG_METHODS):
        return False
    base = func.value
    name = base.attr if isinstance(base, ast.Attribute) else getattr(base, 'id', '')
    return 'log' in name.lower()


def classify(node):
    parent = node.parent
    if parent.__class__.__name__ == 'Index':
        parent = parent.parent
    if isinstance(parent, ast.keyword):
        call = parent.parent
        if is_log(call):
            return 'log'
        return 'ui' if parent.arg in UI_KEYWORDS else 'other'
    if isinstance(parent, ast.Call):
        if is_log(parent):
            return 'log'
        if isinstance(getattr(parent, 'parent', None), ast.Raise):
            return 'raise'
        return 'ui' if call_name(parent) in UI_CALLS else 'other'
    if isinstance(parent, ast.Compare):
        return 'compare'
    if isinstance(parent, ast.Subscript):
        return 'subscript'
    if isinstance(parent, ast.Dict) and any(key is node for key in parent.keys):
        return 'dict_key'
    return 'other'


def render_fstring(node):
    parts = []
    for item in node.values:
        if isinstance(item, ast.Constant) and isinstance(item.value, str):
            parts.append(item.value)
        else:
            parts.append('{}')
    return ''.join(parts)


def scan_source(text, name='<src>'):
    """Список найденных строк: dict(file, line, category, text)."""
    tree = ast.parse(text)
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            child.parent = parent
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                skip.add(id(first.value))
        if isinstance(node, ast.JoinedStr):
            for inner in ast.walk(node):
                if inner is not node:
                    skip.add(id(inner))
    found = []
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.JoinedStr):
            value = render_fstring(node)
            if CYR.search(value):
                found.append(dict(file=name, line=node.lineno, category='fstring', text=value))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and CYR.search(node.value):
            found.append(dict(file=name, line=node.lineno, category=classify(node), text=node.value))
    found.sort(key=lambda item: item['line'])
    return found


def iter_files(root):
    root = Path(root)
    for path in sorted(root.rglob('*.py')):
        parts = path.relative_to(root).parts[:-1]
        if any(part.startswith(('_', '.')) or part in SKIP_DIRS for part in parts):
            continue
        if path.name.startswith('apply_patch_') or path.name in ('i18n_scan.py', 'i18n_wrap.py'):
            continue
        yield path


def scan_project(root):
    root = Path(root)
    result = {}
    errors = []
    for path in iter_files(root):
        rel = path.relative_to(root).as_posix()
        try:
            items = scan_source(path.read_text(encoding='utf-8'), rel)
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            errors.append('%s: %s' % (rel, exc))
            continue
        if items:
            result[rel] = items
    return result, errors


def build_report(result, errors=()):
    total = Counter()
    unique = set()
    per_file = {}
    for rel, items in result.items():
        counts = Counter(item['category'] for item in items)
        per_file[rel] = counts
        total.update(counts)
        unique.update(item['text'] for item in items)
    lines = ['Русских строк: %d, уникальных: %d, файлов: %d' % (sum(total.values()), len(unique), len(result)), '']
    lines.append('По категориям: ' + ', '.join('%s=%d' % (name, total.get(name, 0)) for name in CATEGORIES))
    lines.append('')
    lines.append('Файлы (по убыванию):')
    for rel, counts in sorted(per_file.items(), key=lambda pair: -sum(pair[1].values())):
        detail = ' '.join('%s=%d' % (name, counts[name]) for name in CATEGORIES if counts.get(name))
        lines.append('  %4d  %s  [%s]' % (sum(counts.values()), rel, detail))
    risky = [item for items in result.values() for item in items if item['category'] in RISKY]
    lines.append('')
    lines.append('Опасные места (русский текст как идентификатор): %d' % len(risky))
    for item in risky:
        lines.append('  %s:%d [%s] %s' % (item['file'], item['line'], item['category'], item['text'][:60].replace('\n', ' ')))
    if errors:
        lines.append('')
        lines.append('Не удалось разобрать:')
        lines.extend('  ' + error for error in errors)
    return '\n'.join(lines) + '\n'


def write_outputs(root, result, errors=()):
    root = Path(root)
    report = build_report(result, errors)
    (root / '_i18n_report.txt').write_text(report, encoding='utf-8')
    rows = ['file\tline\tcategory\ttext']
    for items in result.values():
        for item in items:
            rows.append('%s\t%d\t%s\t%s' % (item['file'], item['line'], item['category'], item['text'].replace('\\', '\\\\').replace('\t', '\\t').replace('\n', '\\n')))
    (root / '_i18n_strings.tsv').write_text('\n'.join(rows) + '\n', encoding='utf-8')
    return report


def main(argv=None):
    root = Path(__file__).resolve().parents[1]
    try:
        sys.stdout.reconfigure(errors='replace')
    except (AttributeError, ValueError):
        pass
    result, errors = scan_project(root)
    print(write_outputs(root, result, errors))
    print('Файлы _i18n_report.txt и _i18n_strings.tsv записаны в', root)
    return 0


if __name__ == '__main__':
    sys.exit(main())
