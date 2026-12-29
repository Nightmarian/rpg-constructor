"""Обёртка русских строк интерфейса в _() для перевода. По умолчанию ничего не меняет.

python tools/i18n_wrap.py                  - проверка папки editor/: что будет обёрнуто, что требует ручной правки
python tools/i18n_wrap.py --apply [файлы]  - применить (бэкап в _backup_wrap_<время>/), без файлов - вся папка editor/
python tools/i18n_wrap.py --diff файл      - показать изменения одного файла (не записывая)
python tools/i18n_wrap.py --restore [папка] - вернуть файлы из бэкапа (по умолчанию из последнего _backup_wrap_*)
Результат проверки: _i18n_wrap_report.txt в корне проекта.

Что делает:
- 'Текст'                     -> _('Текст')
- 'Удалить «' + name + '»?'   -> _('Удалить «{0}»?').format(name)
- f'Кадр {n} из {m}'          -> _('Кадр {0} из {1}').format(n, m)   (нужен Python 3.12+ для запуска инструмента)
Не трогает: журнал (log.*), пути (root / 'Папка'), ключи данных (d['Ключ']), имена файлов в Path/open/join,
docstring, строки с пометкой  # noi18n  в той же строке, строки без русского слова (короче двух букв подряд).
Имя _ как «мусорная» переменная (for _ in ..., lambda _: ..., def f(_)) переименовывается в _ignored,
потому что иначе оно закрыло бы _() для перевода. Файл с except ... as _, def _ или _= пропускается с пояснением.
Совместимо с Python 3.8 по синтаксису; идемпотентно (уже обёрнутое не меняется).
"""
import ast
import datetime
import difflib
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

try:
    from tools.i18n_scan import CYR, is_log
except ImportError:
    from i18n_scan import CYR, is_log

ROOT = Path(__file__).resolve().parents[1]
IMPORT_LINE = 'from support.i18n import _'
WORD = re.compile('[А-Яа-яЁёІіЇїЄєҐґ]{2}')
TR_NAMES = {'_', 'ngettext', 'pgettext'}
DATA_CALLS = {'Path', 'open', 'join', 'joinpath', 'exists', 'is_file', 'is_dir', 'mkdir', 'glob', 'rglob', 'get', 'pop', 'setdefault', 'getattr', 'hasattr', 'setattr', 'startswith', 'endswith', 'split', 'rsplit', 'replace', 'strip', 'lstrip', 'rstrip', 'count', 'find', 'index', 'compile', 'match', 'search', 'sub', 'fullmatch', 'findall', 'import_module'}
KEY_ONLY = {'get', 'pop', 'setdefault', 'getattr', 'setattr'}
SKIP_TEXTS = {'Язык / Language', 'Как в системе / System', 'Язык сменится после перезапуска программы.\nThe language will change after the program is restarted.'}
CONVERSIONS = {115: '!s', 114: '!r', 97: '!a'}
FSTRING_OK = sys.version_info >= (3, 12)


def call_name(call):
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    return func.id if isinstance(func, ast.Name) else ''


def is_tr_call(node):
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in TR_NAMES


class Edit:
    def __init__(self, start, end, kind, parts=None):
        self.start, self.end, self.kind, self.parts, self.children = start, end, kind, parts or [], []


class Source:
    def __init__(self, text):
        self.text = text
        self.lines = text.split('\n')
        self.starts = []
        pos = 0
        for line in self.lines:
            self.starts.append(pos)
            pos += len(line) + 1

    def offset(self, lineno, col):
        line = self.lines[lineno - 1]
        return self.starts[lineno - 1] + len(line.encode('utf-8')[:col].decode('utf-8', 'ignore'))

    def span(self, node):
        return self.offset(node.lineno, node.col_offset), self.offset(node.end_lineno, node.end_col_offset)

    def has_pragma(self, node):
        return 'noi18n' in self.lines[node.lineno - 1]


def escape(text):
    return text.replace('{', '{{').replace('}', '}}')


def flatten(node, out):
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        flatten(node.left, out)
        flatten(node.right, out)
    else:
        out.append(node)


def rename_spots(tree, src):
    """(список (start, end), конфликт). Все Name/arg с именем _ будут переименованы."""
    spots = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and node.name == '_':
            return [], 'определение _ (строка %d)' % node.lineno
        if isinstance(node, ast.alias) and (node.asname == '_' or node.name == '_'):
            return [], 'импорт _ (строка %d)' % getattr(node, 'lineno', 0)
        if isinstance(node, ast.ExceptHandler) and node.name == '_':
            return [], 'except ... as _ (строка %d): переименуйте вручную' % node.lineno
        if isinstance(node, ast.keyword) and node.arg == '_':
            return [], 'именованный аргумент _= (строка %d)' % node.value.lineno
        if isinstance(node, (ast.Global, ast.Nonlocal)) and '_' in node.names:
            return [], 'global/nonlocal _ (строка %d)' % node.lineno
        if (isinstance(node, ast.Name) and node.id == '_') or (isinstance(node, ast.arg) and node.arg == '_'):
            start = src.offset(node.lineno, node.col_offset)
            if src.text[start:start + 1] != '_':
                return [], 'не удалось найти _ (строка %d)' % node.lineno
            spots.append((start, start + 1))
    return spots, None


def has_our_import(tree):
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == 'support.i18n' and any(a.name == '_' and a.asname is None for a in node.names):
            return True
    return False


def docstring_ids(tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.add(id(first.value))
    return found


def collect(tree, src, info):
    edits = []
    docs = docstring_ids(tree)

    def note(kind, node, text, reason=''):
        info[kind].append((node.lineno, reason, text.replace('\n', ' ')[:70]))

    def const_edit(node):
        text = node.value
        if not WORD.search(text) or id(node) in docs or text in SKIP_TEXTS or src.has_pragma(node):
            return
        parent = node.parent
        if parent.__class__.__name__ == 'Index':
            parent = parent.parent
        if isinstance(parent, ast.Expr):
            return
        if isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Div):
            note('skipped', node, text, 'путь')
            return
        if isinstance(parent, ast.Subscript):
            note('skipped', node, text, 'ключ данных')
            return
        if isinstance(parent, ast.Call) and node in parent.args and call_name(parent) in DATA_CALLS:
            first = parent.args.index(node) == 0
            if first or call_name(parent) not in KEY_ONLY:
                note('skipped', node, text, 'аргумент ' + call_name(parent) + '()')
                return
        if isinstance(parent, ast.Compare):
            note('review', node, text, 'compare')
        elif isinstance(parent, ast.Dict) and any(key is node for key in parent.keys):
            note('review', node, text, 'dict_key')
        start, end = src.span(node)
        edits.append(Edit(start, end, 'const'))
        info['wrapped']['const'] += 1

    def chain_edit(root):
        parts = []
        flatten(root, parts)
        consts = [p for p in parts if isinstance(p, ast.Constant)]
        if any(not isinstance(c.value, str) for c in consts):
            return False
        if not any(WORD.search(c.value) for c in consts) or any(src.has_pragma(c) for c in consts):
            return False
        template = []
        pieces = []
        count = 0
        for part in parts:
            if isinstance(part, ast.Constant):
                template.append(escape(part.value))
            else:
                template.append('{%d}' % count)
                pieces.append(src.span(part))
                count += 1
        start, end = src.span(root)
        edit = Edit(start, end, 'chain', [''.join(template), pieces])
        edits.append(edit)
        info['wrapped']['chain'] += 1
        for part in parts:
            if not isinstance(part, ast.Constant):
                visit(part)
        return True

    def fstring_edit(node):
        if not any(isinstance(v, ast.Constant) and WORD.search(v.value) for v in node.values):
            return False
        if not FSTRING_OK:
            note('manual', node, render_hint(node), 'f-строки: запустите инструмент на Python 3.12+')
            return True
        template, pieces = [], []
        for value in node.values:
            if isinstance(value, ast.Constant):
                template.append(escape(value.value))
                continue
            span = src.span(value.value)
            if CYR.search(src.text[span[0]:span[1]]):
                note('manual', node, render_hint(node), 'русский текст внутри выражения f-строки')
                return True
            spec = ''
            if value.format_spec is not None:
                if not all(isinstance(v, ast.Constant) for v in value.format_spec.values):
                    note('manual', node, render_hint(node), 'сложный формат в f-строке')
                    return True
                spec = ':' + ''.join(v.value for v in value.format_spec.values)
            template.append('{%d%s%s}' % (len(pieces), CONVERSIONS.get(value.conversion, ''), spec))
            pieces.append(span)
        start, end = src.span(node)
        edits.append(Edit(start, end, 'fstring', [''.join(template), pieces]))
        info['wrapped']['fstring'] += 1
        return True

    def render_hint(node):
        return ''.join(v.value if isinstance(v, ast.Constant) else '{}' for v in node.values)

    def visit(node):
        if is_tr_call(node) or (isinstance(node, ast.Call) and is_log(node)):
            return
        if isinstance(node, ast.JoinedStr):
            fstring_edit(node)
            return
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and not (isinstance(node.parent, ast.BinOp) and isinstance(node.parent.op, ast.Add)):
            parts = []
            flatten(node, parts)
            if any(isinstance(p, ast.Constant) and isinstance(p.value, str) and WORD.search(p.value) for p in parts):
                if chain_edit(node):
                    return
                note('manual', node, 'сложная склейка строк', 'не удалось преобразовать')
                return
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            const_edit(node)
            return
        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(tree)
    return edits


def build_tree(edits):
    edits.sort(key=lambda e: (e.start, -e.end))
    top, stack = [], []
    for edit in edits:
        while stack and not (edit.start >= stack[-1].start and edit.end <= stack[-1].end):
            stack.pop()
        (stack[-1].children if stack else top).append(edit)
        stack.append(edit)
    return top


def render_range(text, start, end, children):
    out, pos = [], start
    for child in children:
        if child.start < pos:
            continue
        out.append(text[pos:child.start])
        out.append(render(text, child))
        pos = child.end
    out.append(text[pos:end])
    return ''.join(out)


def render(text, edit):
    if edit.kind == 'rename':
        return edit.parts[0]
    if edit.kind == 'const':
        return '_(' + text[edit.start:edit.end] + ')'
    template, pieces = edit.parts
    args = []
    for start, end in pieces:
        inner = [c for c in edit.children if c.start >= start and c.end <= end]
        args.append(render_range(text, start, end, inner))
    if not args:
        return '_(' + repr(template) + ')'
    return '_(' + repr(template) + ').format(' + ', '.join(args) + ')'


def import_position(tree, lines_count):
    body = tree.body
    index = 0
    last = None
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        last = body[0].end_lineno
        index = 1
    while index < len(body) and isinstance(body[index], (ast.Import, ast.ImportFrom)):
        last = body[index].end_lineno
        index += 1
    return last or 0


def transform(text, name='<src>'):
    """(новый_текст, info). info: wrapped Counter, manual/skipped/review списки, conflict, renamed."""
    info = dict(wrapped=Counter(), manual=[], skipped=[], review=[], conflict=None, renamed=0)
    tree = ast.parse(text)
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            child.parent = parent
    ours = has_our_import(tree)
    src = Source(text)
    edits = collect(tree, src, info)
    if not edits:
        return text, info
    if not ours:
        spots, conflict = rename_spots(tree, src)
        if conflict:
            info['conflict'] = conflict
            info['wrapped'] = Counter()
            return text, info
        new_name = '_ignored_' if re.search(r'\b_ignored\b', text) else '_ignored'
        for start, end in spots:
            edit = Edit(start, end, 'rename')
            edit.parts = [new_name]
            edits.append(edit)
        info['renamed'] = len(spots)
    top = build_tree(edits)
    result = render_range(text, 0, len(text), top)
    if not ours:
        lines = result.split('\n')
        lines.insert(import_position(tree, len(lines)), IMPORT_LINE)
        result = '\n'.join(lines)
    return result, info


def read_text(path):
    raw = path.read_bytes()
    crlf = b'\r\n' in raw
    bom = raw.startswith(b'\xef\xbb\xbf')
    text = raw.decode('utf-8-sig').replace('\r\n', '\n')
    return text, crlf, bom


def write_text(path, text, crlf, bom):
    if crlf:
        text = text.replace('\n', '\r\n')
    path.write_bytes((b'\xef\xbb\xbf' if bom else b'') + text.encode('utf-8'))


def default_files(root):
    return sorted(p for p in (Path(root) / 'editor').glob('*.py'))


def resolve(root, names):
    if not names:
        return default_files(root)
    result = []
    for name in names:
        path = (Path(root) / name)
        result.extend(sorted(path.glob('*.py')) if path.is_dir() else [path])
    return result


def run(root, files, apply=False, stamp=None):
    root = Path(root)
    report = []
    totals = Counter()
    renamed = 0
    problems = []
    backup = root / ('_backup_wrap_' + (stamp or datetime.datetime.now().strftime('%Y%m%d_%H%M%S')))
    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            text, crlf, bom = read_text(path)
            new, info = transform(text, rel)
            ast.parse(new, feature_version=(3, 8))
        except Exception as exc:
            problems.append('%s: ошибка %s' % (rel, exc))
            continue
        if info['conflict']:
            problems.append('%s: пропущен - %s' % (rel, info['conflict']))
            continue
        count = sum(info['wrapped'].values())
        totals.update(info['wrapped'])
        renamed += info['renamed']
        if count:
            extra = (' переименовано_=%d' % info['renamed']) if info['renamed'] else ''
            report.append('%4d  %s  [%s%s]' % (count, rel, ' '.join('%s=%d' % kv for kv in sorted(info['wrapped'].items())), extra))
        for kind, title in (('manual', 'РУЧНАЯ ПРАВКА'), ('review', 'ПРОВЕРИТЬ (русский текст как идентификатор)'), ('skipped', 'ПРОПУЩЕНО')):
            for line, reason, snippet in info[kind]:
                problems.append('%s:%d [%s: %s] %s' % (rel, line, title, reason, snippet))
        if apply and new != text:
            target = backup / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            write_text(path, new, crlf, bom)
    head = ['Режим: %s' % ('ПРИМЕНЕНО, бэкап ' + backup.name if apply else 'проверка (файлы не менялись)'), 'Обёрнуто: %d (%s), переименовано имён _: %d' % (sum(totals.values()), ', '.join('%s=%d' % kv for kv in sorted(totals.items())), renamed), '', 'Файлы:'] + report + ['', 'Замечания: %d' % len(problems)] + problems
    return '\n'.join(head) + '\n'


def restore(root, name=None):
    """Возвращает файлы из бэкапа _backup_wrap_* (последнего или указанного). -> (число файлов, имя папки)."""
    root = Path(root)
    if name:
        folder = root / name
    else:
        found = sorted(root.glob('_backup_wrap_*'))
        if not found:
            return 0, ''
        folder = found[-1]
    count = 0
    for path in sorted(folder.rglob('*')):
        if path.is_file():
            target = root / path.relative_to(folder)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            count += 1
    return count, folder.name


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        sys.stdout.reconfigure(errors='replace')
    except (AttributeError, ValueError):
        pass
    if args[:1] == ['--restore']:
        count, folder = restore(ROOT, args[1] if len(args) > 1 else None)
        print('Возвращено файлов: %d (из %s)' % (count, folder or 'бэкап не найден'))
        return 0
    if args[:1] == ['--diff']:
        path = ROOT / args[1]
        text, _crlf, _bom = read_text(path)
        new, _info = transform(text, args[1])
        sys.stdout.writelines(difflib.unified_diff(text.splitlines(True), new.splitlines(True), args[1], args[1] + ' (после)'))
        return 0
    apply = '--apply' in args
    names = [a for a in args if not a.startswith('--')]
    report = run(ROOT, resolve(ROOT, names), apply)
    (ROOT / '_i18n_wrap_report.txt').write_text(report, encoding='utf-8')
    print(report)
    return 0


if __name__ == '__main__':
    sys.exit(main())
