"""Инструмент перевода интерфейса: сбор строк _() -> .pot/.po, сборка .mo, псевдоязык. Python 3.8.

python tools/i18n_tool.py extract [папки]   - собрать строки из _() (по умолчанию editor), обновить locales/rpg.pot, uk.po, en.po
python tools/i18n_tool.py status            - сколько строк переведено
python tools/i18n_tool.py todo uk [N]       - выписать N непереведённых строк в _i18n_todo_uk.txt (для переводчика/ассистента)
python tools/i18n_tool.py import uk файл    - загрузить переведённые строки (формат «код | перевод») обратно в locales/uk.po
python tools/i18n_tool.py compile           - собрать assets/locales/<язык>/LC_MESSAGES/rpg.mo из .po
python tools/i18n_tool.py pseudo            - собрать псевдоязык qq в _i18n_pseudo/ (run_pseudo.bat запускает с ним редактор)
Перевод не попадает в .mo, если в нём лишние поля {N} или не совпадают %s/%d (иначе игра упала бы при показе).
"""
import ast
import hashlib
import re
import struct
import sys
from array import array
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ('uk', 'en')
SCAN_DIRS = ('editor',)
PLURAL_SLAVIC = 'nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);'
PLURALS = {'ru': PLURAL_SLAVIC, 'uk': PLURAL_SLAVIC, 'qq': PLURAL_SLAVIC, 'en': 'nplurals=2; plural=(n != 1);'}
BRACE = re.compile(r'\{(\d+)(?:![rsa])?(?::[^{}]*)?\}')
PERCENT = re.compile(r'%(?:\([^)]+\))?[-+ #0]*\d*(?:\.\d+)?[sdifrxXeEgGc]')
TODO_LINE = re.compile(r'^\s*([0-9a-f]{6})\s*\|\s?(.*)$')


class Entry:
    def __init__(self, msgid, plural=None, ctx=None):
        self.msgid, self.plural, self.ctx = msgid, plural, ctx
        self.strs, self.refs, self.flags = [], [], set()

    @property
    def key(self):
        return (self.ctx or '', self.msgid, self.plural or '')

    @property
    def code(self):
        return hashlib.sha1(((self.ctx or '') + '\x04' + self.msgid + '\x04' + (self.plural or '')).encode('utf-8')).hexdigest()[:6]


def quote(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r') + '"'


def unquote(text):
    out, i = [], 0
    table = {'n': '\n', 't': '\t', '"': '"', '\\': '\\', 'r': '\r'}
    while i < len(text):
        if text[i] == '\\' and i + 1 < len(text):
            out.append(table.get(text[i + 1], text[i:i + 2]))
            i += 2
        else:
            out.append(text[i])
            i += 1
    return ''.join(out)


def placeholders(text):
    plain = text.replace('{{', '').replace('}}', '').replace('%%', '')
    return set(BRACE.findall(plain)), Counter(PERCENT.findall(plain))


def translation_problem(entry, text):
    """Текст ошибки, если перевод может сломать форматирование, иначе None."""
    source_braces, source_percent = placeholders(entry.msgid)
    if entry.plural:
        extra_braces, extra_percent = placeholders(entry.plural)
        source_braces |= extra_braces
        source_percent = source_percent if source_percent == extra_percent else source_percent + extra_percent
    braces, percent = placeholders(text)
    if braces - source_braces:
        return 'лишние поля {%s}' % ', '.join(sorted(braces - source_braces))
    if not entry.plural and percent != source_percent:
        return 'не совпадают %-поля'
    return None


def extract_source(text, name):
    """Строки из вызовов _(), ngettext(), pgettext() одного файла -> список Entry."""
    found = []
    tree = ast.parse(text)

    def const(node):
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
            continue
        func, args = node.func.id, node.args
        entry = None
        if func == '_' and args and const(args[0]) is not None:
            entry = Entry(const(args[0]))
        elif func == 'ngettext' and len(args) >= 2 and const(args[0]) is not None and const(args[1]) is not None:
            entry = Entry(const(args[0]), plural=const(args[1]))
        elif func == 'pgettext' and len(args) >= 2 and const(args[0]) is not None and const(args[1]) is not None:
            entry = Entry(const(args[1]), ctx=const(args[0]))
        if entry is not None and entry.msgid:
            entry.refs.append('%s:%d' % (name, node.lineno))
            found.append(entry)
    found.sort(key=lambda e: int(e.refs[0].rsplit(':', 1)[1]))
    return found


def extract_project(root, dirs=SCAN_DIRS):
    entries = OrderedDict()
    errors = []
    for folder in dirs:
        for path in sorted((Path(root) / folder).rglob('*.py')):
            if any(part.startswith(('_', '.')) for part in path.relative_to(root).parts[:-1]):
                continue
            rel = path.relative_to(root).as_posix()
            try:
                found = extract_source(path.read_text(encoding='utf-8'), rel)
            except (OSError, SyntaxError, UnicodeDecodeError) as exc:
                errors.append('%s: %s' % (rel, exc))
                continue
            for entry in found:
                known = entries.get(entry.key)
                if known is None:
                    entries[entry.key] = entry
                else:
                    known.refs.extend(entry.refs)
                    known.plural = known.plural or entry.plural
    return entries, errors


def parse_po(text):
    entries = OrderedDict()
    state = {'cur': None, 'field': None}

    def fresh():
        return {'ctx': None, 'id': None, 'plural': None, 'str': OrderedDict(), 'refs': [], 'flags': set()}

    def flush():
        cur = state['cur']
        state['cur'], state['field'] = None, None
        if cur is None or cur['id'] is None or cur['id'] == '':
            return
        entry = Entry(cur['id'], cur['plural'], cur['ctx'])
        entry.strs = [cur['str'][i] for i in sorted(cur['str'])]
        entry.refs, entry.flags = cur['refs'], cur['flags']
        entries[entry.key] = entry

    for raw in text.split('\n'):
        line = raw.strip()
        if not line:
            flush()
            continue
        if line.startswith('#~'):
            continue
        if line.startswith('#'):
            cur = state['cur']
            if cur is not None and cur['str']:
                flush()
            if state['cur'] is None:
                state['cur'] = fresh()
            if line.startswith('#,'):
                state['cur']['flags'].update(f.strip() for f in line[2:].split(',') if f.strip())
            elif line.startswith('#:'):
                state['cur']['refs'].extend(line[2:].split())
            continue
        match = re.match(r'^(msgctxt|msgid_plural|msgid|msgstr(?:\[(\d+)\])?)\s+"(.*)"$', line)
        if match:
            word, index, value = match.group(1), match.group(2), unquote(match.group(3))
            if state['cur'] is None or (word in ('msgid', 'msgctxt') and state['cur']['str']):
                flush()
                state['cur'] = fresh()
            cur = state['cur']
            if word == 'msgctxt':
                cur['ctx'], state['field'] = value, ('ctx', None)
            elif word == 'msgid':
                cur['id'], state['field'] = value, ('id', None)
            elif word == 'msgid_plural':
                cur['plural'], state['field'] = value, ('plural', None)
            else:
                number = int(index) if index is not None else 0
                cur['str'][number] = value
                state['field'] = ('str', number)
        elif line.startswith('"') and line.endswith('"') and state['cur'] is not None and state['field']:
            cur, (name, number) = state['cur'], state['field']
            value = unquote(line[1:-1])
            if name == 'str':
                cur['str'][number] += value
            else:
                cur[name] = (cur[name] or '') + value
    flush()
    return entries


def header(lang):
    lines = ['Project-Id-Version: RPG Constructor', 'Language: %s' % (lang or ''), 'MIME-Version: 1.0', 'Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: 8bit']
    if lang in PLURALS:
        lines.append('Plural-Forms: ' + PLURALS[lang])
    return '\n'.join(lines) + '\n'


def plural_count(lang):
    match = re.search(r'nplurals=(\d+)', PLURALS.get(lang, PLURALS['en']))
    return int(match.group(1))


def write_po(entries, lang):
    out = ['msgid ""', 'msgstr ' + quote(header(lang)), '']
    for entry in entries.values():
        if entry.refs:
            out.append('#: ' + ' '.join(entry.refs))
        if entry.flags:
            out.append('#, ' + ', '.join(sorted(entry.flags)))
        if entry.ctx:
            out.append('msgctxt ' + quote(entry.ctx))
        out.append('msgid ' + quote(entry.msgid))
        if entry.plural:
            out.append('msgid_plural ' + quote(entry.plural))
            count = plural_count(lang)
            for i in range(count):
                out.append('msgstr[%d] %s' % (i, quote(entry.strs[i] if i < len(entry.strs) else '')))
        else:
            out.append('msgstr ' + quote(entry.strs[0] if entry.strs else ''))
        out.append('')
    return '\n'.join(out)


def merge(fresh, old):
    """Новые строки из кода + переводы из старого .po. -> (entries, добавлено, устарело)."""
    result = OrderedDict()
    for key, entry in fresh.items():
        known = old.get(key)
        item = Entry(entry.msgid, entry.plural, entry.ctx)
        item.refs = entry.refs
        if known is not None:
            item.strs, item.flags = list(known.strs), set(known.flags)
        result[key] = item
    added = sum(1 for key in fresh if key not in old)
    obsolete = sum(1 for key in old if key not in fresh)
    return result, added, obsolete


def build_mo(messages):
    keys = sorted(messages)
    offsets, ids, strs = [], b'', b''
    for key in keys:
        offsets.append((len(ids), len(key), len(strs), len(messages[key])))
        ids += key + b'\0'
        strs += messages[key] + b'\0'
    keystart = 7 * 4 + 16 * len(keys)
    valuestart = keystart + len(ids)
    koffsets, voffsets = [], []
    for o1, l1, o2, l2 in offsets:
        koffsets += [l1, o1 + keystart]
        voffsets += [l2, o2 + valuestart]
    head = struct.pack('Iiiiiii', 0x950412DE, 0, len(keys), 7 * 4, 7 * 4 + len(keys) * 8, 0, 0)
    return head + array('i', koffsets + voffsets).tobytes() + ids + strs


def catalog(entries, lang):
    """-> (bytes .mo, число переведённых, список проблем)."""
    messages = {b'': header(lang).encode('utf-8')}
    done, problems = 0, []
    for entry in entries.values():
        if 'fuzzy' in entry.flags:
            continue
        forms = entry.strs
        needed = plural_count(lang) if entry.plural else 1
        if len(forms) < needed or not all(forms[:needed]):
            continue
        bad = next((translation_problem(entry, text) for text in forms[:needed] if translation_problem(entry, text)), None)
        if bad:
            problems.append('%s: %s - %s' % (entry.refs[0] if entry.refs else '?', bad, entry.msgid[:50]))
            continue
        key = (entry.ctx + '\x04' if entry.ctx else '') + entry.msgid + ('\0' + entry.plural if entry.plural else '')
        messages[key.encode('utf-8')] = '\0'.join(forms[:needed]).encode('utf-8')
        done += 1
    return build_mo(messages), done, problems


def read_entries(path):
    return parse_po(Path(path).read_text(encoding='utf-8')) if Path(path).is_file() else OrderedDict()


def cmd_extract(root, dirs=SCAN_DIRS):
    root = Path(root)
    fresh, errors = extract_project(root, dirs)
    folder = root / 'locales'
    folder.mkdir(exist_ok=True)
    (folder / 'rpg.pot').write_text(write_po(fresh, None), encoding='utf-8')
    lines = ['Строк в коде: %d' % len(fresh)]
    for lang in TARGETS:
        merged, added, obsolete = merge(fresh, read_entries(folder / (lang + '.po')))
        (folder / (lang + '.po')).write_text(write_po(merged, lang), encoding='utf-8')
        lines.append('%s.po: новых %d, устаревших убрано %d' % (lang, added, obsolete))
    lines.extend('Ошибка разбора ' + e for e in errors)
    return '\n'.join(lines)


def cmd_status(root):
    lines = []
    for lang in TARGETS:
        entries = read_entries(Path(root) / 'locales' / (lang + '.po'))
        total = len(entries)
        done = sum(1 for e in entries.values() if e.strs and all(e.strs) and 'fuzzy' not in e.flags)
        lines.append('%s: переведено %d из %d' % (lang, done, total))
    return '\n'.join(lines)


def cmd_compile(root):
    root = Path(root)
    lines = []
    for lang in TARGETS:
        entries = read_entries(root / 'locales' / (lang + '.po'))
        data, done, problems = catalog(entries, lang)
        target = root / 'assets' / 'locales' / lang / 'LC_MESSAGES' / 'rpg.mo'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        lines.append('%s: в rpg.mo %d из %d строк' % (lang, done, len(entries)))
        lines.extend('  ПРОПУЩЕНО ' + p for p in problems)
    return '\n'.join(lines)


def cmd_pseudo(root):
    fresh, _errors = extract_project(root)
    for entry in fresh.values():
        entry.strs = ['[' + entry.msgid + ']'] if not entry.plural else ['[' + entry.msgid + ']', '[' + entry.plural + ']', '[' + entry.plural + ']']
    data, done, _problems = catalog(fresh, 'qq')
    target = Path(root) / '_i18n_pseudo' / 'qq' / 'LC_MESSAGES' / 'rpg.mo'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return 'Псевдоязык qq: %d строк -> %s' % (done, target.relative_to(root).as_posix())


def escape_line(text):
    return text.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t')


def todo_text(root, lang, limit=120):
    """-> (текст порции для переводчика, сколько строк в порции, сколько осталось всего)."""
    entries = read_entries(Path(root) / 'locales' / (lang + '.po'))
    pending = [e for e in entries.values() if not e.plural and not (e.strs and e.strs[0]) and 'fuzzy' not in e.flags]
    todo = pending[:limit]
    names = {'uk': 'украинский', 'en': 'английский'}
    head = ['# Переведи на %s. Формат строки: «код | текст». Верни те же строки с тем же кодом.' % names.get(lang, lang),
            '# Не меняй {0}, {1}, %s, %d, \\n и знаки « » … — их порядок можно менять, но нельзя удалять и придумывать новые.',
            '# Названия кнопок и меню делай короткими. Комментарии со знаком # возвращать не нужно.', '']
    body = ['%s | %s' % (e.code, escape_line(e.msgid)) for e in todo]
    return '\n'.join(head + body) + '\n', len(todo), len(pending)


def cmd_todo(root, lang, limit=120):
    root = Path(root)
    text, count, remaining = todo_text(root, lang, limit)
    path = root / ('_i18n_todo_%s.txt' % lang)
    path.write_text(text, encoding='utf-8')
    return 'В %s выписано %d строк (осталось всего %d)' % (path.name, count, remaining)


def fix_edges(msgid, text):
    """Пробелы и переводы строк по краям берём из оригинала (чат и переводчики их обрезают)."""
    lead = msgid[:len(msgid) - len(msgid.lstrip())]
    trail = msgid[len(msgid.rstrip()):]
    return lead + text.strip() + trail if text.strip() else text


def import_text(root, lang, text_in):
    """Загружает переводы «код | текст» из строки. -> (принято, пропущено, список ошибок)."""
    target = Path(root) / 'locales' / (lang + '.po')
    entries = read_entries(target)
    by_code = {e.code: e for e in entries.values()}
    taken, errors, skipped = 0, [], 0
    for number, line in enumerate(text_in.replace('\r\n', '\n').split('\n'), 1):
        if not line.strip() or line.lstrip().startswith(('#', '```')):
            continue
        match = TODO_LINE.match(line)
        if not match or match.group(1) not in by_code:
            skipped += 1
            errors.append('строка %d не распознана: %s' % (number, line[:60]))
            continue
        entry = by_code[match.group(1)]
        text = fix_edges(entry.msgid, unquote(match.group(2)))
        problem = translation_problem(entry, text)
        if not text.strip():
            skipped += 1
        elif problem:
            errors.append('%s: %s - %s' % (match.group(1), problem, text[:50]))
        else:
            entry.strs, taken = [text], taken + 1
            entry.flags.discard('fuzzy')
    target.write_text(write_po(entries, lang), encoding='utf-8')
    return taken, skipped, errors


def cmd_import(root, lang, file):
    taken, skipped, errors = import_text(root, lang, Path(file).read_text(encoding='utf-8'))
    return '\n'.join(['Загружено переводов: %d, пропущено: %d' % (taken, skipped)] + ['  ' + e for e in errors])


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        sys.stdout.reconfigure(errors='replace')
    except (AttributeError, ValueError):
        pass
    command = args[0] if args else 'status'
    if command == 'extract':
        print(cmd_extract(ROOT, tuple(args[1:]) or SCAN_DIRS))
    elif command == 'status':
        print(cmd_status(ROOT))
    elif command == 'compile':
        print(cmd_compile(ROOT))
    elif command == 'pseudo':
        print(cmd_pseudo(ROOT))
    elif command == 'todo' and len(args) >= 2:
        print(cmd_todo(ROOT, args[1], int(args[2]) if len(args) > 2 else 120))
    elif command == 'import' and len(args) >= 3:
        print(cmd_import(ROOT, args[1], args[2]))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
