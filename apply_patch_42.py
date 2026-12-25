# -*- coding: utf-8 -*-
"""Патч 42: окно слежения tools/ask.py не размывается на ноутбуках с масштабом Windows (DPI-aware). Запускать в корне проекта."""
import json
import os
import shutil
import sys
import time

DATA = json.loads(r'''{"ops": [{"file": "tools/ask.py", "kind": "replace", "old": "def watch(root):\n    import tkinter as tk\n    from tkinter import ttk\n    win = tk.Tk()\n    win.title('ask: \u0441\u043b\u0435\u0436\u0443 \u0437\u0430 \u0431\u0443\u0444\u0435\u0440\u043e\u043c')\n    win.geometry('460x300')\n", "new": "def make_dpi_aware():\n    if os.name != 'nt':\n        return\n    try:\n        import ctypes\n        try:\n            ctypes.windll.shcore.SetProcessDpiAwareness(1)\n        except Exception:\n            ctypes.windll.user32.SetProcessDPIAware()\n    except Exception:\n        pass\n\n\ndef watch(root):\n    make_dpi_aware()\n    import tkinter as tk\n    from tkinter import ttk\n    win = tk.Tk()\n    win.title('ask: \u0441\u043b\u0435\u0436\u0443 \u0437\u0430 \u0431\u0443\u0444\u0435\u0440\u043e\u043c')\n    k = max(1.0, win.winfo_fpixels('1i') / 96.0)\n    win.geometry('%dx%d' % (round(460 * k), round(300 * k)))\n"}, {"file": "tools/ask.py", "kind": "replace", "old": "              wraplength=430).pack(anchor='w', padx=10)", "new": "              wraplength=round(430 * k)).pack(anchor='w', padx=10)"}], "new": {}}''')


class PatchError(Exception):
    pass


def read(path):
    raw = open(path, 'rb').read().decode('utf-8')
    return raw.replace('\r\n', '\n'), '\r\n' in raw


def block_of(payload, indent):
    return [(indent + line) if line.strip() else '' for line in payload.split('\n')]


def apply_op(text, op):
    if op['kind'] == 'replace':
        if op['new'] in text:
            return text
        if text.count(op['old']) != 1:
            raise PatchError('не найден фрагмент: ' + op['old'])
        return text.replace(op['old'], op['new'])
    lines = text.split('\n')
    hits = [i for i, line in enumerate(lines) if line.strip() == op['anchor']]
    if len(hits) != op.get('expect', 1):
        raise PatchError('строка-якорь найдена %d раз (нужно %d): %s' % (len(hits), op.get('expect', 1), op['anchor']))
    i = hits[op.get('which', 1) - 1]
    indent = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
    block = block_of(op['payload'], indent)
    if '\n'.join(block).rstrip() in text:
        return text
    if op['kind'] == 'before':
        lines[i:i] = block
    else:
        lines[i + 1:i + 1] = block
    return '\n'.join(lines)


def main():
    root = os.getcwd()
    if not os.path.isdir(os.path.join(root, 'engine')) or not os.path.isdir(os.path.join(root, 'editor')):
        print('Запустите скрипт из корня проекта (там, где папки engine и editor).')
        return 1
    texts, styles, problems = {}, {}, []
    for op in DATA['ops']:
        path = os.path.join(root, op['file'])
        try:
            if op['file'] not in texts:
                texts[op['file']], styles[op['file']] = read(path)
            texts[op['file']] = apply_op(texts[op['file']], op)
        except (PatchError, OSError) as exc:
            problems.append(op['file'] + ': ' + str(exc))
    for name, text in texts.items():
        try:
            compile(text, name, 'exec')
        except SyntaxError as exc:
            problems.append(name + ': синтаксическая ошибка после правки: ' + str(exc))
    if problems:
        print('Патч НЕ применён, файлы не изменены. Проблемы:')
        for line in problems:
            print(' -', line)
        return 2
    backup = os.path.join(root, '_backup_patch42_' + time.strftime('%Y%m%d_%H%M%S'))
    for name in list(texts) + [n for n in DATA['new'] if os.path.exists(os.path.join(root, n))]:
        src = os.path.join(root, name)
        if os.path.exists(src):
            dst = os.path.join(backup, name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    for name, text in texts.items():
        data = text.replace('\n', '\r\n') if styles[name] else text
        with open(os.path.join(root, name), 'wb') as fh:
            fh.write(data.encode('utf-8'))
    for name, text in DATA['new'].items():
        dst = os.path.join(root, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as fh:
            fh.write(text.replace('\n', '\r\n').encode('utf-8'))
    print('Готово. Изменено файлов:', len(texts), '; добавлено:', len(DATA['new']))
    print('Копии старых файлов:', backup)
    return 0


if __name__ == '__main__':
    code = main()
    if len(sys.argv) < 2:
        input('Нажмите Enter...')
    sys.exit(code)
