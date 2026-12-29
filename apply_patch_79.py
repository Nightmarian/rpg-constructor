import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
match = re.search(r'apply_patch_(\d+)', Path(__file__).name)
NUMBER = match.group(1) if match else 'X'

TRANSLATIONS = r'''import hashlib
import re

MAIN = 'ru'
HOLDER = re.compile(r'\{[A-Za-z]+_\d+\}')


def key(text):
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:8]


def _add(found, text):
    if isinstance(text, str) and text.strip():
        found.setdefault(key(text), text)


def _walk(node, found):
    if isinstance(node, dict):
        kind = node.get('type')
        if kind == 'text':
            _add(found, node.get('name'))
            _add(found, node.get('text'))
        elif kind == 'choice':
            _add(found, node.get('name'))
            _add(found, node.get('text'))
            for option in node.get('options') or []:
                if isinstance(option, dict):
                    _add(found, option.get('label'))
        for value in node.values():
            _walk(value, found)
    elif isinstance(node, list):
        for value in node:
            _walk(value, found)


def collect(project):
    """Все тексты игры: код -> исходный русский текст (без повторов)."""
    found = {}
    _walk({k: v for k, v in project.items() if k != 'translations'}, found)
    for item in (project.get('items') or {}).values():
        if isinstance(item, dict):
            _add(found, item.get('name'))
            _add(found, item.get('description'))
    return found


def holders(text):
    return sorted(HOLDER.findall(text))


def holders_ok(source, translated):
    return holders(source) == holders(translated)


def tables(project):
    data = project.get('translations')
    return data if isinstance(data, dict) else {}


def translate(project, language, text):
    if not language or not isinstance(text, str) or not text:
        return text
    table = tables(project).get(language)
    if not isinstance(table, dict) or not table:
        return text
    value = table.get(key(text))
    return value if isinstance(value, str) and value.strip() else text


def available(project):
    return [lang for lang, table in tables(project).items() if isinstance(table, dict) and table]


def choose(project, preferred='auto', system=None):
    """Язык игры: выбор игрока, иначе язык системы, иначе основной язык проекта."""
    main = project.get('main_language') or MAIN
    have = available(project)
    if preferred == main or preferred in have:
        return preferred
    if system is None:
        try:
            from support.i18n import system_language
            system = system_language()
        except Exception:
            system = main
    if system == main or system in have:
        return system
    return main


def status(project, language):
    found = collect(project)
    table = tables(project).get(language)
    table = table if isinstance(table, dict) else {}
    done = sum(1 for code in found if str(table.get(code, '')).strip())
    outdated = sum(1 for code in table if code not in found)
    return done, len(found), outdated
'''

TOOL = r'''import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

NAMES = {'en': 'английский', 'uk': 'украинский', 'ru': 'русский'}


def esc(text):
    return text.replace('\\', '\\\\').replace('\r', '').replace('\n', '\\n')


def unesc(text):
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        if c == '\\' and i + 1 < len(text) and text[i + 1] in 'n\\':
            out.append('\n' if text[i + 1] == 'n' else '\\')
            i += 2
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def clip_get():
    import tkinter
    window = tkinter.Tk()
    window.withdraw()
    try:
        return window.clipboard_get()
    finally:
        window.destroy()


def clip_set(text):
    import tkinter
    window = tkinter.Tk()
    window.withdraw()
    window.clipboard_clear()
    window.clipboard_append(text)
    window.update()
    window.after(400, window.quit)
    window.mainloop()
    window.destroy()


def load(path):
    from project import storage
    return storage.load(path, ROOT)


def raw_table(path, language):
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    data = raw.get('translations')
    table = data.get(language) if isinstance(data, dict) else None
    return table if isinstance(table, dict) else {}


def cmd_todo(path, language, count):
    from project.translations import collect
    found = collect(load(path))
    table = raw_table(path, language)
    pending = [(code, text) for code, text in found.items() if not str(table.get(code, '')).strip()]
    chunk = pending[:count]
    name = NAMES.get(language, language)
    lines = ['# Переведи на ' + name + '. Формат строки: «код | текст». Верни те же строки с тем же кодом.',
             '# Это реплики, имена и предметы игры: переводи естественно, имена собственные оставляй или транслитерируй.',
             '# Не меняй {var_001}, {item_001}, \\n и знаки « » … — их порядок можно менять, но нельзя удалять и придумывать новые.',
             '# Комментарии со знаком # возвращать не нужно.', '']
    lines += [code + ' | ' + esc(text) for code, text in chunk]
    body = '\n'.join(lines)
    target = Path(path).with_name('translate_' + language + '_todo.txt')
    target.write_text(body, encoding='utf-8')
    print('Всего строк: %d, не переведено: %d, в порции: %d' % (len(found), len(pending), len(chunk)))
    print('Порция сохранена в ' + str(target))
    try:
        clip_set(body)
        print('И скопирована в буфер обмена: вставьте её в чат.')
    except Exception as exc:
        print('Буфер обмена недоступен (%s): откройте файл выше.' % exc)
    return 0


def cmd_import(path, language, source):
    from project.translations import collect, holders_ok
    found = collect(load(path))
    text = clip_get() if source == 'clip' else Path(source).read_text(encoding='utf-8')
    accepted = {}
    bad = []
    unknown = 0
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#') or ' | ' not in line:
            continue
        code, value = line.split(' | ', 1)
        code = code.strip()
        value = unesc(value.rstrip('\r\n'))
        if code not in found:
            unknown += 1
        elif not value.strip():
            continue
        elif not holders_ok(found[code], value):
            bad.append(code)
        else:
            accepted[code] = value
    if not accepted:
        print('Нечего импортировать. Принято: 0, отклонено: %d, неизвестных кодов: %d' % (len(bad), unknown))
        return 1
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    shutil.copy2(str(path), str(path) + '.before_translate')
    data = raw.setdefault('translations', {})
    data.setdefault(language, {}).update(accepted)
    tmp = Path(str(path) + '.tmp')
    tmp.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)
    print('Принято: %d. Отклонено (не совпали {…}): %d %s. Неизвестных кодов: %d.' % (len(accepted), len(bad), ' '.join(bad[:10]), unknown))
    print('Копия проекта: ' + str(path) + '.before_translate')
    print('Закройте проект в редакторе перед импортом или откройте его заново после.')
    return 0


def cmd_status(path):
    from project.translations import status
    project = load(path)
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    languages = sorted(set(['en', 'uk']) | set((raw.get('translations') or {}).keys()))
    for language in languages:
        done, total, outdated = status(dict(project, translations=raw.get('translations') or {}), language)
        print('%s: переведено %d из %d, устаревших %d' % (language, done, total, outdated))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description='Переводы текстов игры внутри project.json')
    sub = parser.add_subparsers(dest='command')
    one = sub.add_parser('todo')
    one.add_argument('project')
    one.add_argument('language')
    one.add_argument('--count', type=int, default=300)
    two = sub.add_parser('import')
    two.add_argument('project')
    two.add_argument('language')
    two.add_argument('source', help='файл или clip (буфер обмена)')
    three = sub.add_parser('status')
    three.add_argument('project')
    args = parser.parse_args(argv)
    if args.command == 'todo':
        return cmd_todo(args.project, args.language, args.count)
    if args.command == 'import':
        return cmd_import(args.project, args.language, args.source)
    if args.command == 'status':
        return cmd_status(args.project)
    parser.print_help()
    return 2


if __name__ == '__main__':
    sys.exit(main())
'''

TEST = r'''import copy
import types
import unittest

from project import translations as tr

HELLO = 'Привет, {var_001}!'
PROJECT = {
    'items': {'item_001': {'name': 'Ключ', 'description': 'Открывает дверь'}},
    'maps': {'a': {'events': [{'pages': [{'commands': [
        {'type': 'text', 'name': 'Аня', 'text': HELLO},
        {'type': 'comment', 'text': 'не для игры'},
        {'type': 'choice', 'name': '', 'text': 'Идём?',
         'options': [{'label': 'Да', 'commands': [{'type': 'text', 'name': '', 'text': 'Вперёд'}]}, {'label': 'Нет', 'commands': []}],
         'cancel': [{'type': 'text', 'name': '', 'text': 'Ладно'}]},
        {'type': 'if', 'condition': {}, 'then': [{'type': 'text', 'name': 'Аня', 'text': HELLO}], 'else': []},
    ]}]}]}},
    'translations': {'en': {}},
}


def with_english():
    p = copy.deepcopy(PROJECT)
    p['translations'] = {'en': {tr.key(HELLO): 'Hello, {var_001}!', tr.key('Да'): '  '}}
    return p


class Translations(unittest.TestCase):
    def test_key_is_stable(self):
        self.assertEqual(len(tr.key('a')), 8)
        self.assertEqual(tr.key('Да'), tr.key('Да'))
        self.assertNotEqual(tr.key('Да'), tr.key('Нет'))

    def test_collect_texts(self):
        found = tr.collect(PROJECT)
        self.assertEqual(set(found.values()), {'Аня', HELLO, 'Идём?', 'Да', 'Нет', 'Вперёд', 'Ладно', 'Ключ', 'Открывает дверь'})
        self.assertEqual(len(found), 9)

    def test_translate_and_fallback(self):
        p = with_english()
        self.assertEqual(tr.translate(p, 'en', HELLO), 'Hello, {var_001}!')
        self.assertEqual(tr.translate(p, 'en', 'Нет'), 'Нет')
        self.assertEqual(tr.translate(p, 'en', 'Да'), 'Да')
        self.assertEqual(tr.translate(p, 'uk', HELLO), HELLO)
        self.assertEqual(tr.translate(p, None, HELLO), HELLO)

    def test_placeholders(self):
        self.assertTrue(tr.holders_ok('Привет, {var_001}', 'Hello {var_001}'))
        self.assertTrue(tr.holders_ok('{var_001} {item_002}', '{item_002} / {var_001}'))
        self.assertFalse(tr.holders_ok('{var_001}', 'Hello'))
        self.assertFalse(tr.holders_ok('Привет', '{var_002}'))

    def test_choose_language(self):
        p = with_english()
        self.assertEqual(tr.choose(p, 'auto', 'en'), 'en')
        self.assertEqual(tr.choose(p, 'auto', 'uk'), 'ru')
        self.assertEqual(tr.choose(p, 'auto', 'ru'), 'ru')
        self.assertEqual(tr.choose(p, 'en', 'ru'), 'en')
        self.assertEqual(tr.choose(p, 'ru', 'en'), 'ru')
        self.assertEqual(tr.choose(PROJECT, 'auto', 'en'), 'ru')

    def test_status(self):
        self.assertEqual(tr.status(with_english(), 'en'), (1, 9, 0))

    def test_world_uses_translation(self):
        try:
            from engine.world import World
        except ImportError:
            self.skipTest('engine.world is unavailable')
        fake = types.SimpleNamespace(language='en', project=with_english())
        self.assertEqual(World.tr(fake, HELLO), 'Hello, {var_001}!')
        fake.language = None
        self.assertEqual(World.tr(fake, HELLO), HELLO)


if __name__ == '__main__':
    unittest.main()
'''

TBAT = '@echo off\r\nchcp 65001 >nul\r\ncd /d "%~dp0"\r\npython tools\\project_translate.py %*\r\npause\r\n'


EDITS = {
    'engine/world.py': ('def tr(self, text)', [
        ("        self.project = project\n        self.map_id = project['start_map']\n", "        self.project = project\n        self.language = None\n        self.map_id = project['start_map']\n", 1),
        ("    def fill_vars(self, text):\n", "    def tr(self, text):\n        if not self.language:\n            return text\n        from project.translations import translate\n        return translate(self.project, self.language, text)\n\n    def fill_vars(self, text):\n", 1),
        ("self.fill_vars(c.get('name', '')), self.fill_vars(c.get('text', ''))", "self.fill_vars(self.tr(c.get('name', ''))), self.fill_vars(self.tr(c.get('text', '')))", 2),
        ("labels=[o['label'] for o in options]", "labels=[self.tr(o['label']) for o in options]", 1),
    ]),
    'engine/player_app.py': ('choose_language', [
        ("        self.world = World(self.root, self.project)\n", "        self.world = World(self.root, self.project)\n        from project.translations import choose as choose_language\n        self.world.language = choose_language(self.project, 'auto')\n        log.info('Язык игры: %s', self.world.language)\n", 1),
    ]),
    'engine/menu.py': ('self.world.tr(', [
        ("name=item.get('name', key), count=count", "name=self.world.tr(item.get('name', key)), count=count", 1),
        ("name=item.get('name', chosen), text=item.get('description', '')", "name=self.world.tr(item.get('name', chosen)), text=self.world.tr(item.get('description', ''))", 1),
    ]),
}

NEW_FILES = {
    'project/translations.py': TRANSLATIONS,
    'tools/project_translate.py': TOOL,
    'tests/test_translations.py': TEST,
    'translate_game.bat': TBAT,
}


def main():
    plans = []
    for rel, (marker, edits) in EDITS.items():
        path = ROOT / rel
        if not path.exists():
            print('Не найден файл ' + rel + '. Положите патч в корень проекта.')
            return 1
        raw = path.read_bytes().decode('utf-8')
        crlf = '\r\n' in raw
        text = raw.replace('\r\n', '\n')
        if marker in text:
            print(rel + ': уже обновлён, пропускаю.')
            continue
        for old, new, count in edits:
            found = text.count(old)
            if found != count:
                print('%s: ожидал %d совпадений, нашёл %d для фрагмента:\n%s' % (rel, count, found, old))
                print('Ничего не изменено. Пришлите этот файл (ASK/LINES), поправлю патч.')
                return 1
            text = text.replace(old, new)
        plans.append((rel, path, raw, text.replace('\n', '\r\n') if crlf else text))
    backup = ROOT / ('_backup_patch%s_translations' % NUMBER)
    for rel, path, raw, new in plans:
        target = backup / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw.encode('utf-8'))
        path.write_bytes(new.encode('utf-8'))
        print(rel + ': обновлён')
    for rel, content in NEW_FILES.items():
        path = ROOT / rel
        if path.exists() and rel != 'translate_game.bat':
            old = path.read_bytes().decode('utf-8').replace('\r\n', '\n')
            if old == content:
                continue
            target = backup / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode('utf-8'))
        print(rel + ': записан')
    print('Готово. Проверка: python -m unittest tests.test_translations')
    return 0


if __name__ == '__main__':
    sys.exit(main())
