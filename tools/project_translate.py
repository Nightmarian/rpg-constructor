import argparse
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
