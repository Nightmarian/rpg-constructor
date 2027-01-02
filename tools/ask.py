#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ask.py - собирает из проекта нужные куски кода одним блоком и кладёт в буфер обмена.

Примеры (из корня проекта):
  python tools/ask.py "scene_click interact"       поиск по словам: функции/классы целиком
  python tools/ask.py --grep "Слои интерактивной"   где встречается текст (в т.ч. надписи UI)
  python tools/ask.py --outline world               список функций файла (по части пути)
  python tools/ask.py --full engine/world.py        файл целиком
  python tools/ask.py --lines engine/world.py:100-180
  python tools/ask.py --tree                        карта проекта
Если ответ длиннее лимита, он режется на части: --part 2, --part 3 ...

Режим без команд:  python tools/ask.py --watch   (или двойной клик по ask.bat в корне проекта)
Окно следит за буфером обмена. Скопируйте блок запроса из чата, и он сам заменится
найденным кодом; останется вставить его в чат. Формат строк запроса:
  ASK: слова для поиска      GREP: текст      OUTLINE: часть пути      FULL: путь
  LINES: путь:от-до          TREE
  TEST: tests.test_event_area  (запуск тестов; без аргумента - все)
"""
import argparse
import ast
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE) if os.path.basename(HERE).lower() == 'tools' else HERE
SKIP = {'__pycache__', 'venv', 'env', 'node_modules', 'dist', 'build', 'build_win7', 'site-packages'}
MAX_BODY = 120


class Entry:
    def __init__(self, path, kind, name, qual, start, end, parent):
        self.path, self.kind, self.name, self.qual = path, kind, name, qual
        self.start, self.end, self.parent = start, end, parent
        self.children = []
        self.own = ''

    @property
    def size(self):
        return self.end - self.start + 1


def read_text(path):
    raw = open(path, 'rb').read()
    for enc in ('utf-8-sig', 'cp1251'):
        try:
            return raw.decode(enc).replace('\r\n', '\n').replace('\r', '\n')
        except UnicodeDecodeError:
            pass
    return raw.decode('utf-8', 'replace').replace('\r\n', '\n')


def iter_files(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not x.startswith(('_', '.')))
        for f in sorted(files):
            if f.endswith('.py') and os.path.join(d, f) != os.path.abspath(__file__) \
                    and not re.match(r'apply_patch_\d+\.py$', f):
                yield os.path.join(d, f)


class Project:
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.entries = {}
        for full in iter_files(root):
            rel = os.path.relpath(full, root).replace('\\', '/')
            text = read_text(full)
            lines = text.split('\n')
            self.files[rel] = lines
            self.entries[rel] = self._index(rel, text, lines)

    @staticmethod
    def _index(rel, text, lines):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return []
        found = []

        def walk(node, prefix, parent):
            for ch in ast.iter_child_nodes(node):
                if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    start = min([ch.lineno] + [d.lineno for d in ch.decorator_list])
                    kind = 'class' if isinstance(ch, ast.ClassDef) else 'def'
                    e = Entry(rel, kind, ch.name, prefix + ch.name, start, ch.end_lineno, parent)
                    found.append(e)
                    if parent is not None:
                        parent.children.append(e)
                    walk(ch, e.qual + '.', e)
                else:
                    walk(ch, prefix, parent)

        walk(tree, '', None)
        for e in found:
            covered = set()
            for c in e.children:
                covered.update(range(c.start, c.end + 1))
            e.own = '\n'.join(lines[i - 1] for i in range(e.start, e.end + 1) if i not in covered).lower()
        return found

    def module_lines(self, rel):
        covered = set()
        for e in self.entries[rel]:
            if e.parent is None:
                covered.update(range(e.start, e.end + 1))
        return [(i, l) for i, l in enumerate(self.files[rel], 1) if i not in covered]

    def enclosing(self, rel, line):
        best = None
        for e in self.entries[rel]:
            if e.start <= line <= e.end and (best is None or e.size < best.size):
                best = e
        return best.qual if best else '(уровень модуля)'

    def match_files(self, part):
        part = part.replace('\\', '/').lower()
        exact = [r for r in self.files if r.lower() == part]
        if exact:
            return exact
        return [r for r in self.files if part in r.lower()]


def score_entry(e, kws):
    total, hit = 0, 0
    name, qual = e.name.lower(), e.qual.lower()
    if e.size > MAX_BODY and not any(k in qual for k in kws):
        return 0
    for k in kws:
        c = 0
        if k in name:
            c += 8
        elif k in qual:
            c += 4
        c += min(e.own.count(k), 5)
        if c:
            hit += 1
            total += c
    return total + 10 * hit if hit else 0


def render_entry(e, lines):
    head = '### %s:%d-%d  %s %s' % (e.path, e.start, e.end, e.kind, e.qual)
    if e.size <= MAX_BODY:
        body = '\n'.join(lines[e.start - 1:e.end])
    else:
        first = lines[e.start - 1:e.start + 13]
        outline = ['    # %s %s  (строки %d-%d)' % (c.kind, c.name, c.start, c.end) for c in e.children]
        body = '\n'.join(first) + '\n    ...\n' + '\n'.join(outline) + \
            '\n    # [крупный блок: тело опущено, запросите нужную вложенную функцию по имени или через --lines]'
    return head + '\n```python\n' + body + '\n```'


def mode_query(pr, words, top):
    kws = [w.lower() for w in re.split(r'[\s,;]+', ' '.join(words)) if len(w) >= 2]
    if not kws:
        return 'Пустой запрос.'
    scored = []
    file_score = {}
    for rel, entries in pr.entries.items():
        fs = sum(1 for k in kws if k in rel.lower()) * 6
        for e in entries:
            s = score_entry(e, kws)
            if s:
                scored.append((s, e))
                fs += s
        if fs:
            file_score[rel] = fs
    scored.sort(key=lambda x: -x[0])
    chosen = [e for _, e in scored[:top]]
    chosen_set = set(id(e) for e in chosen)

    def covered_by_parent(e):
        p = e.parent
        while p is not None:
            if id(p) in chosen_set and p.size <= MAX_BODY:
                return True
            p = p.parent
        return False

    chosen = [e for e in chosen if not covered_by_parent(e)]
    chosen.sort(key=lambda e: (-file_score.get(e.path, 0), e.path, e.start))

    out = ['# ask: ' + ' '.join(kws), '# файлов проанализировано: %d' % len(pr.files), '']
    top_files = sorted(file_score.items(), key=lambda x: -x[1])[:6]
    if top_files:
        out.append('## Файлы-кандидаты')
        for rel, s in top_files:
            out.append('- %s (%d строк, релевантность %d)' % (rel, len(pr.files[rel]), s))
        out.append('')
    if chosen:
        out.append('## Найденные функции и классы')
        for e in chosen:
            out.append(render_entry(e, pr.files[e.path]))
            out.append('')
    else:
        out.append('Функций и классов по этим словам не найдено. Попробуйте --grep "текст" или --tree.')
        out.append('')

    names = {}
    for entries in pr.entries.values():
        for e in entries:
            names.setdefault(e.name.lower(), []).append(e)
    calls = []
    for k in kws:
        if k in names:
            rx = re.compile(r'\b' + re.escape(k) + r'\b\s*\(', re.I)
            n = 0
            for rel, lines in pr.files.items():
                for i, l in enumerate(lines, 1):
                    s = l.strip()
                    if rx.search(l) and not s.startswith(('def ', 'class ', '#')):
                        calls.append('%s:%d [%s]: %s' % (rel, i, pr.enclosing(rel, i), s[:140]))
                        n += 1
                        if n >= 8:
                            break
                if n >= 8:
                    break
    if calls:
        out.append('## Где вызывается')
        out.extend(calls)
        out.append('')

    mod = []
    for rel in pr.files:
        for i, l in pr.module_lines(rel):
            low = l.lower()
            if low.strip() and any(k in low for k in kws):
                mod.append('%s:%d: %s' % (rel, i, l.strip()[:140]))
    if mod:
        out.append('## Строки вне функций (константы, импорты, таблицы)')
        out.extend(mod[:15])
        out.append('')

    imp_files = []
    for e in chosen:
        if e.path not in imp_files:
            imp_files.append(e.path)
    for rel in imp_files[:3]:
        imps = [l for l in pr.files[rel] if l.startswith(('import ', 'from '))][:25]
        if imps:
            out.append('## Импорты %s' % rel)
            out.extend(imps)
            out.append('')
    return '\n'.join(out)


def mode_grep(pr, text):
    low = text.lower()
    out = ['# grep: ' + text, '']
    n = 0
    for rel, lines in pr.files.items():
        for i, l in enumerate(lines, 1):
            if low in l.lower():
                out.append('%s:%d [%s]: %s' % (rel, i, pr.enclosing(rel, i), l.strip()[:160]))
                n += 1
                if n >= 80:
                    out.append('... остальное обрезано, уточните запрос')
                    return '\n'.join(out)
    if n == 0:
        out.append('Ничего не найдено.')
    return '\n'.join(out)


def mode_outline(pr, part):
    files = pr.match_files(part)
    if not files:
        return 'Файл не найден: ' + part
    out = []
    for rel in files:
        out.append('## %s (%d строк)' % (rel, len(pr.files[rel])))
        for e in pr.entries[rel]:
            depth = e.qual.count('.')
            out.append('%s%s %s  (%d-%d)' % ('  ' * depth, e.kind, e.name, e.start, e.end))
        out.append('')
    return '\n'.join(out)


def find_text_file(root, part):
    part = part.replace('\\', '/').strip('/')
    if not part or '..' in part.split('/'):
        return None
    path = os.path.join(root, *part.split('/'))
    if not os.path.isfile(path):
        path = None
        low = part.lower()
        for d, dirs, files in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x not in SKIP and not x.startswith(('_', '.')))
            for f in sorted(files):
                full = os.path.join(d, f)
                rel = os.path.relpath(full, root).replace('\\', '/').lower()
                if rel == low or rel.endswith('/' + low):
                    path = full
                    break
            if path:
                break
    if not path or not path.lower().endswith(DATA_EXT):
        return None
    if os.path.getsize(path) > 200000:
        return 'Файл слишком большой (>200 КБ): ' + part
    rel = os.path.relpath(path, root).replace('\\', '/')
    text = read_text(path)
    return '### %s (полностью, %d строк)\n```\n%s\n```' % (rel, text.count('\n') + 1, text)


def mode_full(pr, part):
    files = pr.match_files(part)
    if not files:
        other = find_text_file(pr.root, part)
        if other:
            return other
        return 'Файл не найден: ' + part
    out = []
    for rel in files:
        out.append('### %s (полностью, %d строк)' % (rel, len(pr.files[rel])))
        out.append('```python')
        out.append('\n'.join(pr.files[rel]))
        out.append('```')
        out.append('')
    return '\n'.join(out)


def mode_lines(pr, spec):
    m = re.match(r'^(.+):(\d+)-(\d+)$', spec)
    if not m:
        return 'Формат: путь:от-до, например engine/world.py:100-180'
    files = pr.match_files(m.group(1))
    if not files:
        return 'Файл не найден: ' + m.group(1)
    a, b = int(m.group(2)), int(m.group(3))
    rel = files[0]
    return '### %s:%d-%d\n```python\n%s\n```' % (rel, a, b, '\n'.join(pr.files[rel][a - 1:b]))


def mode_tree(pr):
    out = ['# карта проекта (%d файлов .py)' % len(pr.files)]
    for rel in sorted(pr.files):
        top = [e for e in pr.entries[rel] if e.parent is None]
        out.append('%s  %d строк, %d верхних def/class' % (rel, len(pr.files[rel]), len(top)))
    return '\n'.join(out)


DATA_EXT = ('.bat', '.spec', '.md', '.json', '.txt', '.cfg', '.ini', '.toml', '.po')


def _short_doc(text):
    try:
        doc = ast.get_docstring(ast.parse(text))
    except SyntaxError:
        return ''
    return doc.strip().split('\n')[0][:110] if doc else ''


def mode_map(pr):
    out = ['# карта проекта: %d модулей .py' % len(pr.files), '', '## Модули .py']
    for rel in sorted(pr.files):
        lines = pr.files[rel]
        doc = _short_doc('\n'.join(lines))
        out.append('%s (%d строк)%s' % (rel, len(lines), ' - ' + doc if doc else ''))
        funcs, classes = [], []
        for e in pr.entries[rel]:
            if e.parent is not None:
                continue
            if e.kind == 'def':
                funcs.append(e.name)
            else:
                meth = [c.name for c in e.children if c.kind == 'def' and not c.name.startswith('_')]
                more = ' +%d' % (len(meth) - 20) if len(meth) > 20 else ''
                if rel.startswith('tests/'):
                    classes.append('%s[тестов: %d]' % (e.name, len([m for m in meth if m.startswith('test')])))
                else:
                    classes.append('%s[%s%s]' % (e.name, ', '.join(meth[:20]), more))
        if classes:
            out.append('  class: ' + '; '.join(classes))
        if funcs:
            more = ' +%d' % (len(funcs) - 40) if len(funcs) > 40 else ''
            out.append('  def: ' + ', '.join(funcs[:40]) + more)
    groups = {}
    for d, dirs, files in os.walk(pr.root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not x.startswith(('_', '.')))
        for f in sorted(files):
            if f.lower().endswith(DATA_EXT):
                rel = os.path.relpath(d, pr.root).replace('\\', '/')
                groups.setdefault('' if rel == '.' else rel, []).append(f)
    out += ['', '## Прочие файлы']
    for g in sorted(groups):
        names = groups[g]
        extra = ' +%d' % (len(names) - 15) if len(names) > 15 else ''
        out.append('%s/: %s%s' % (g or '.', ', '.join(names[:15]), extra))
    notes = os.path.join(pr.root, 'PROJECT_NOTES.md')
    if os.path.isfile(notes):
        out += ['', '## PROJECT_NOTES.md', read_text(notes)]
    return '\n'.join(out)


def split_parts(text, limit):
    parts, cur, size = [], [], 0
    for line in text.split('\n'):
        n = len(line) + 1
        if size + n > limit and cur:
            parts.append('\n'.join(cur))
            cur, size = [], 0
        cur.append(line)
        size += n
    if cur:
        parts.append('\n'.join(cur))
    return parts or ['']


def copy_clip(text):
    try:
        if os.name == 'nt':
            subprocess.run(['clip'], input=text.encode('utf-16'), check=True)
        elif sys.platform == 'darwin':
            subprocess.run(['pbcopy'], input=text.encode('utf-8'), check=True)
        else:
            subprocess.run(['xclip', '-selection', 'clipboard'], input=text.encode('utf-8'), check=True)
        return True
    except Exception:
        return False


PREFIXES = ('ASK', 'GREP', 'OUTLINE', 'FULL', 'LINES', 'TREE', 'MAP', 'TEST')
REQ_RX = re.compile(r'^\s*(ASK|GREP|OUTLINE|FULL|LINES|TREE|MAP|TEST)\b\s*:?\s*(.*)$', re.I)


def parse_request(text):
    """Возвращает список (команда, аргумент) или None, если это не запрос."""
    text = text.lstrip('\ufeff')
    items = []
    for line in text.split('\n'):
        line = line.strip().strip('`')
        if not line:
            continue
        m = REQ_RX.match(line)
        if not m:
            return None
        items.append((m.group(1).upper(), m.group(2).strip()))
    if not items or len(items) > 12:
        return None
    return items


def mode_test(root, arg):
    args = [x for x in arg.split() if x]
    if not args:
        args = ['discover', '-s', 'tests', '-t', '.']
    if not all(re.match(r'^[\w.\-/]+$', x) for x in args):
        return 'TEST: недопустимые символы в аргументах'
    cmd = [sys.executable, '-m', 'unittest'] + args
    try:
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
        r = subprocess.run(cmd, cwd=root, capture_output=True, timeout=300, env=env)
    except subprocess.TimeoutExpired:
        return '# test: превышено время ожидания (300 с)'
    out = (r.stdout + b'\n' + r.stderr).decode('utf-8', 'replace')
    lines = out.replace('\r\n', '\n').split('\n')
    if len(lines) > 220:
        lines = lines[:20] + ['... (середина вывода обрезана) ...'] + lines[-190:]
    return '# test: python -m unittest %s  (код возврата %d)\n```\n%s\n```' % (' '.join(args), r.returncode, '\n'.join(lines).strip())


def run_request(root, items, top=8):
    pr = Project(root)
    blocks = []
    for cmd, arg in items:
        if cmd == 'MAP':
            blocks.append(mode_map(pr))
        elif cmd == 'TREE':
            blocks.append(mode_tree(pr))
        elif cmd == 'TEST':
            blocks.append(mode_test(root, arg))
        elif not arg:
            blocks.append('Пустой аргумент у ' + cmd)
        elif cmd == 'ASK':
            blocks.append(mode_query(pr, [arg], top))
        elif cmd == 'GREP':
            blocks.append(mode_grep(pr, arg))
        elif cmd == 'OUTLINE':
            blocks.append(mode_outline(pr, arg))
        elif cmd == 'FULL':
            blocks.append(mode_full(pr, arg))
        elif cmd == 'LINES':
            blocks.append(mode_lines(pr, arg))
    return '\n\n'.join(blocks)


class Watcher:
    def __init__(self, root, get_clip, set_clip, limit=20000):
        self.root, self.get_clip, self.set_clip = root, get_clip, set_clip
        self.limit = limit
        self.last_seen = None
        self.parts = []
        self.index = 0
        self.log = []

    def status_for(self):
        if not self.parts:
            return 'Жду запрос в буфере обмена…'
        return 'В буфере часть %d из %d' % (self.index + 1, len(self.parts))

    def put_part(self, i):
        self.index = i
        body = self.parts[i]
        if len(self.parts) > 1:
            body = '[часть %d из %d]\n%s\n[конец части %d из %d]' % (i + 1, len(self.parts), body, i + 1, len(self.parts))
        self.set_clip(body)
        self.last_seen = body
        return body

    def process(self, text):
        items = parse_request(text)
        if items is None:
            return False
        try:
            result = run_request(self.root, items)
        except Exception as exc:
            result = 'Ошибка ask.py: %r' % (exc,)
        self.parts = split_parts(result, self.limit)
        self.put_part(0)
        self.log.append('%s -> %d симв., частей: %d' % ('; '.join(c + ' ' + a for c, a in items)[:80], len(result), len(self.parts)))
        return True

    def poll(self):
        try:
            text = self.get_clip()
        except Exception:
            return False
        if text is None or text == self.last_seen:
            return False
        self.last_seen = text
        return self.process(text)

    def next_part(self):
        if self.parts and self.index + 1 < len(self.parts):
            self.put_part(self.index + 1)
            return True
        return False

    def again(self):
        if self.parts:
            self.put_part(self.index)


def make_dpi_aware():
    if os.name != 'nt':
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def watch(root):
    make_dpi_aware()
    import tkinter as tk
    from tkinter import ttk
    win = tk.Tk()
    win.title('ask: слежу за буфером')
    k = max(1.0, win.winfo_fpixels('1i') / 96.0)
    win.geometry('%dx%d' % (round(460 * k), round(300 * k)))
    win.attributes('-topmost', True)

    def get_clip():
        try:
            return win.clipboard_get()
        except tk.TclError:
            return None

    def set_clip(text):
        win.clipboard_clear()
        win.clipboard_append(text)
        win.update()

    w = Watcher(root, get_clip, set_clip)
    try:
        w.last_seen = get_clip()
    except Exception:
        w.last_seen = None
    status = tk.StringVar(value=w.status_for())
    ttk.Label(win, textvariable=status, font=('Segoe UI', 11, 'bold')).pack(anchor='w', padx=10, pady=(10, 2))
    ttk.Label(win, text='Скопируйте блок запроса из чата, затем вставьте результат обратно (Ctrl+V).',
              wraplength=round(430 * k)).pack(anchor='w', padx=10)
    box = tk.Text(win, height=9, wrap='word')
    box.pack(fill='both', expand=True, padx=10, pady=8)
    box.configure(state='disabled')

    def refresh():
        status.set(w.status_for())
        box.configure(state='normal')
        box.delete('1.0', 'end')
        box.insert('end', '\n'.join(reversed(w.log[-30:])))
        box.configure(state='disabled')

    def tick():
        if w.poll():
            refresh()
        win.after(400, tick)

    def do_next():
        w.next_part()
        refresh()

    def do_again():
        w.again()
        refresh()

    row = ttk.Frame(win)
    row.pack(fill='x', padx=10, pady=(0, 6))
    ttk.Button(row, text='Следующая часть', command=do_next).pack(side='left')
    ttk.Button(row, text='Скопировать снова', command=do_again).pack(side='left', padx=6)
    manual = tk.StringVar()
    row2 = ttk.Frame(win)
    row2.pack(fill='x', padx=10, pady=(0, 10))
    entry = ttk.Entry(row2, textvariable=manual)
    entry.pack(side='left', fill='x', expand=True)

    def do_manual(_e=None):
        text = manual.get().strip()
        if text:
            if not REQ_RX.match(text):
                text = 'ASK: ' + text
            w.process(text)
            manual.set('')
            refresh()

    entry.bind('<Return>', do_manual)
    ttk.Button(row2, text='Найти', command=do_manual).pack(side='left', padx=6)
    refresh()
    tick()
    win.mainloop()


def main():
    if os.name == 'nt':
        os.system('chcp 65001 >nul')
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser(description='Сбор кода проекта для чата', add_help=True)
    ap.add_argument('query', nargs='*', help='ключевые слова')
    ap.add_argument('--grep')
    ap.add_argument('--outline')
    ap.add_argument('--full')
    ap.add_argument('--lines')
    ap.add_argument('--tree', action='store_true')
    ap.add_argument('--map', action='store_true')
    ap.add_argument('--top', type=int, default=8)
    ap.add_argument('--max', type=int, default=20000, help='символов в одной части')
    ap.add_argument('--part', type=int, default=1)
    ap.add_argument('--print', action='store_true', help='печатать результат в консоль')
    ap.add_argument('--no-clip', action='store_true')
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('--watch', action='store_true')
    a = ap.parse_args()
    if a.watch:
        watch(a.root)
        return 0
    if not (a.query or a.grep or a.outline or a.full or a.lines or a.tree or a.map):
        print(__doc__)
        return 0
    pr = Project(a.root)
    if a.map:
        text = mode_map(pr)
    elif a.tree:
        text = mode_tree(pr)
    elif a.grep:
        text = mode_grep(pr, a.grep)
    elif a.outline:
        text = mode_outline(pr, a.outline)
    elif a.full:
        text = mode_full(pr, a.full)
    elif a.lines:
        text = mode_lines(pr, a.lines)
    else:
        text = mode_query(pr, a.query, a.top)
    parts = split_parts(text, a.max)
    n = len(parts)
    part = min(max(1, a.part), n)
    body = parts[part - 1]
    if n > 1:
        body = '[часть %d из %d]\n%s\n[конец части %d из %d]' % (part, n, body, part, n)
    out_dir = os.path.join(a.root, '_ask')
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, 'last.txt')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(body)
    copied = (not a.no_clip) and copy_clip(body)
    if a.print:
        print(body)
    print('Готово: %d символов, часть %d из %d.' % (len(body), part, n))
    if copied:
        print('Скопировано в буфер обмена. Вставьте в чат (Ctrl+V).')
    else:
        print('Буфер недоступен. Откройте файл: ' + path)
    if part < n:
        print('Есть ещё части. Следующая: добавьте --part %d' % (part + 1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
