# -*- coding: utf-8 -*-
"""Патч 54: окно «Изображение и кадр»: лист склеивается с фоном (быстрее показ и прокрутка), мягкий шаг прокрутки. Запускать в корне проекта."""
import json
import os
import shutil
import sys
import time

DATA = json.loads(r'''{"ops": [{"file": "editor/preview_scale.py", "kind": "replace", "old": "    return (left, top, max(left + 1, right), max(top + 1, bottom))\n", "new": "    return (left, top, max(left + 1, right), max(top + 1, bottom))\n\n\nBACKGROUND = (48, 52, 60)\n\n\ndef flatten(image, color=BACKGROUND):\n    \"\"\"\u0421\u043a\u043b\u0435\u0438\u0432\u0430\u0435\u0442 \u043f\u0440\u043e\u0437\u0440\u0430\u0447\u043d\u044b\u0439 \u043b\u0438\u0441\u0442 \u0441 \u0444\u043e\u043d\u043e\u043c: \u043d\u0435\u043f\u0440\u043e\u0437\u0440\u0430\u0447\u043d\u044b\u0435 \u043a\u0430\u0440\u0442\u0438\u043d\u043a\u0438 Tk \u043f\u043e\u043a\u0430\u0437\u044b\u0432\u0430\u0435\u0442 \u0438 \u043f\u0440\u043e\u043a\u0440\u0443\u0447\u0438\u0432\u0430\u0435\u0442 \u0431\u044b\u0441\u0442\u0440\u0435\u0435.\"\"\"\n    from PIL import Image\n    base = Image.new('RGBA', image.size, color + (255,))\n    base.alpha_composite(image.convert('RGBA'))\n    return base.convert('RGB')\n"}, {"file": "editor/assets_ui.py", "kind": "replace", "old": "    from editor.preview_scale import fit_scale, next_zoom, view_box, area_covers\n", "new": "    from editor.preview_scale import fit_scale, next_zoom, view_box, area_covers, flatten\n"}, {"file": "editor/assets_ui.py", "kind": "replace", "old": "    canvas.configure(xscrollcommand=lambda a, b: (hbar.set(a, b), later()), yscrollcommand=lambda a, b: (vbar.set(a, b), later()))\n", "new": "    canvas.configure(xscrollcommand=lambda a, b: (hbar.set(a, b), later()), yscrollcommand=lambda a, b: (vbar.set(a, b), later()))\n    canvas.configure(xscrollincrement=60, yscrollincrement=60)\n"}, {"file": "editor/assets_ui.py", "kind": "replace", "old": "    cache = {}\n    shown = {'key': None, 'scale': None, 'job': None, 'area': None}\n    zoom = {'value': None}\n    pending = []\n\n    def sheet_of(key, spec):\n        if key not in cache:\n            with Image.open(spec['file']) as raw:\n                cache[key] = raw.convert('RGBA')\n        return cache[key]\n\n    def preload():\n        import threading\n\n        def work():\n            for name, item in list(p['profiles'].items()):\n                if name not in cache:\n                    try:\n                        with Image.open(item['file']) as raw:\n                            cache.setdefault(name, raw.convert('RGBA'))\n                    except Exception:\n                        pass\n        threading.Thread(target=work, daemon=True).start()\n\n    def set_zoom(value):\n        zoom['value'] = value\n        display()\n\n    def zoom_by(direction):\n        set_zoom(next_zoom(shown['scale'] or 1.0, direction))\n\n    def wheel(event):\n        if event.state & 4:\n            zoom_by(1 if event.delta > 0 else -1)\n        elif event.state & 1:\n            canvas.xview_scroll(-1 if event.delta > 0 else 1, 'units')\n        else:\n            canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')\n        return 'break'\n\n    def draw_view():\n        shown['job'] = None\n        key, scale = shown['key'], shown['scale']\n        if key is None or key not in cache:\n            return\n        sheet = cache[key]\n        view_w = canvas.winfo_width() if canvas.winfo_width() > 50 else 500\n        view_h = canvas.winfo_height() if canvas.winfo_height() > 50 else 450\n        vx, vy = canvas.canvasx(0), canvas.canvasy(0)\n        if area_covers(shown['area'], vx, vy, view_w, view_h, sheet.width * scale, sheet.height * scale):\n            return\n        box = view_box(max(0, vx - view_w * 0.5), max(0, vy - view_h * 0.5), view_w * 2, view_h * 2, scale, sheet.width, sheet.height)\n        part = sheet.crop(box)\n        size = (max(1, round(part.width * scale)), max(1, round(part.height * scale)))\n        photo = ImageTk.PhotoImage(part.resize(size, Image.Resampling.NEAREST))\n        photos[:] = [photo]\n        canvas.delete('sheet')\n        canvas.create_image(round(box[0] * scale), round(box[1] * scale), anchor='nw', image=photo, tags='sheet')\n        canvas.tag_lower('sheet')\n        shown['area'] = (box[0] * scale, box[1] * scale, box[2] * scale, box[3] * scale)\n\n    def later(*_):\n        if shown['job'] is None:\n            shown['job'] = w.after_idle(draw_view)\n\n    def display(*_):\n        if not box.curselection():\n            return\n        key = keys[box.curselection()[0]]\n        selection[0] = key\n        if key == 'none':\n            canvas.delete('all')\n            photos.clear()\n            rects.clear()\n            shown.update(key=None, scale=None)\n            zoom_label.config(text='')\n            return\n        spec = p['profiles'][key]\n        if key not in cache:\n            canvas.delete('all')\n            canvas.create_text(20, 20, anchor='nw', text='\u0417\u0430\u0433\u0440\u0443\u0437\u043a\u0430\u2026', fill='#ffffff')\n            canvas.update_idletasks()\n            shown.update(key=None, scale=None)\n        sheet = sheet_of(key, spec)\n        fw, fh = spec['frame_size']\n        rows = spec['counts']\n        room_w = canvas.winfo_width() if canvas.winfo_width() > 50 else 500\n        room_h = canvas.winfo_height() if canvas.winfo_height() > 50 else 450\n        if zoom['value'] is None:\n            scale = fit_scale(sheet.width, sheet.height, room_w - 4, room_h - 4)\n        else:\n            scale = zoom['value']\n        scale = round(max(0.05, scale), 3)\n        zoom_label.config(text=('\u0410\u0432\u0442\u043e ' if zoom['value'] is None else '') + str(round(scale * 100)) + '%')\n        if shown['key'] != key or shown['scale'] != scale:\n            same = shown['key'] == key\n            fx, fy = canvas.xview()[0], canvas.yview()[0]\n            canvas.delete('all')\n            photos.clear()\n            canvas.configure(scrollregion=(0, 0, max(1, round(sheet.width * scale)), max(1, round(sheet.height * scale))))\n            shown.update(key=key, scale=scale, area=None)\n            canvas.xview_moveto(fx if same else 0)\n            canvas.yview_moveto(fy if same else 0)\n        else:\n            canvas.delete('frame')\n        rects.clear()\n        diagonal = False\n        for row, count in enumerate(rows):\n            for col in range(count):\n                bounds = (col * fw * scale, row * fh * scale, (col + 1) * fw * scale, (row + 1) * fh * scale)\n                if row >= 4:\n                    diagonal = True\n                    canvas.create_rectangle(*bounds, outline='#55606e', dash=(3, 3), width=1, tags='frame')\n                    continue\n                rects.append((bounds, row, col))\n                chosen = row == selection[1] and col == selection[2]\n                canvas.create_rectangle(*bounds, outline='#ffd35e' if chosen else '#7f96ae', width=3 if chosen else 1, tags='frame')\n        note = ' (\u0441\u0435\u0440\u044b\u0435 \u0441\u0442\u0440\u043e\u043a\u0438 \u2014 \u0434\u0438\u0430\u0433\u043e\u043d\u0430\u043b\u0438 \u0433\u0435\u0440\u043e\u044f, \u0438\u0445 \u0432\u044b\u0431\u0438\u0440\u0430\u0442\u044c \u043d\u0435 \u043d\u0443\u0436\u043d\u043e)' if diagonal else ''\n        caption.config(text=spec['name'] + ' \u2014 \u0449\u0451\u043b\u043a\u043d\u0438\u0442\u0435 \u043d\u0443\u0436\u043d\u044b\u0439 \u043a\u0430\u0434\u0440' + note)\n        draw_view()\n\n    def resized(event):\n        if pending:\n            w.after_cancel(pending.pop())\n        pending.append(w.after(150, display))\n", "new": "    cache = {}\n    shown = {'key': None, 'scale': None, 'job': None, 'area': None}\n    zoom = {'value': None}\n    pending = []\n\n    def sheet_of(key, spec):\n        if key not in cache:\n            with Image.open(spec['file']) as raw:\n                cache[key] = flatten(raw)\n        return cache[key]\n\n    def preload():\n        import threading\n\n        def work():\n            for name, item in list(p['profiles'].items()):\n                if name not in cache:\n                    try:\n                        with Image.open(item['file']) as raw:\n                            cache.setdefault(name, flatten(raw))\n                    except Exception:\n                        pass\n        threading.Thread(target=work, daemon=True).start()\n\n    def set_zoom(value):\n        zoom['value'] = value\n        display()\n\n    def zoom_by(direction):\n        set_zoom(next_zoom(shown['scale'] or 1.0, direction))\n\n    def wheel(event):\n        if event.state & 4:\n            zoom_by(1 if event.delta > 0 else -1)\n        elif event.state & 1:\n            canvas.xview_scroll(-1 if event.delta > 0 else 1, 'units')\n        else:\n            canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')\n        return 'break'\n\n    def draw_view():\n        shown['job'] = None\n        key, scale = shown['key'], shown['scale']\n        if key is None or key not in cache:\n            return\n        sheet = cache[key]\n        view_w = canvas.winfo_width() if canvas.winfo_width() > 50 else 500\n        view_h = canvas.winfo_height() if canvas.winfo_height() > 50 else 450\n        vx, vy = canvas.canvasx(0), canvas.canvasy(0)\n        if area_covers(shown['area'], vx, vy, view_w, view_h, sheet.width * scale, sheet.height * scale):\n            return\n        box = view_box(max(0, vx - view_w * 0.5), max(0, vy - view_h * 0.5), view_w * 2, view_h * 2, scale, sheet.width, sheet.height)\n        part = sheet.crop(box)\n        size = (max(1, round(part.width * scale)), max(1, round(part.height * scale)))\n        photo = ImageTk.PhotoImage(part.resize(size, Image.Resampling.NEAREST))\n        photos[:] = [photo]\n        canvas.delete('sheet')\n        canvas.create_image(round(box[0] * scale), round(box[1] * scale), anchor='nw', image=photo, tags='sheet')\n        canvas.tag_lower('sheet')\n        shown['area'] = (box[0] * scale, box[1] * scale, box[2] * scale, box[3] * scale)\n\n    def later(*_):\n        if shown['job'] is None:\n            shown['job'] = w.after_idle(draw_view)\n\n    def display(*_):\n        if not box.curselection():\n            return\n        key = keys[box.curselection()[0]]\n        selection[0] = key\n        if key == 'none':\n            canvas.delete('all')\n            photos.clear()\n            rects.clear()\n            shown.update(key=None, scale=None)\n            zoom_label.config(text='')\n            return\n        spec = p['profiles'][key]\n        if key not in cache:\n            canvas.delete('all')\n            canvas.create_text(20, 20, anchor='nw', text='\u0417\u0430\u0433\u0440\u0443\u0437\u043a\u0430\u2026', fill='#ffffff')\n            canvas.update_idletasks()\n            shown.update(key=None, scale=None)\n        sheet = sheet_of(key, spec)\n        fw, fh = spec['frame_size']\n        rows = spec['counts']\n        room_w = canvas.winfo_width() if canvas.winfo_width() > 50 else 500\n        room_h = canvas.winfo_height() if canvas.winfo_height() > 50 else 450\n        if zoom['value'] is None:\n            scale = fit_scale(sheet.width, sheet.height, room_w - 4, room_h - 4)\n        else:\n            scale = zoom['value']\n        scale = round(max(0.05, scale), 3)\n        zoom_label.config(text=('\u0410\u0432\u0442\u043e ' if zoom['value'] is None else '') + str(round(scale * 100)) + '%')\n        if shown['key'] != key or shown['scale'] != scale:\n            same = shown['key'] == key\n            fx, fy = canvas.xview()[0], canvas.yview()[0]\n            canvas.delete('all')\n            photos.clear()\n            canvas.configure(scrollregion=(0, 0, max(1, round(sheet.width * scale)), max(1, round(sheet.height * scale))))\n            shown.update(key=key, scale=scale, area=None)\n            canvas.xview_moveto(fx if same else 0)\n            canvas.yview_moveto(fy if same else 0)\n        else:\n            canvas.delete('frame')\n        rects.clear()\n        diagonal = False\n        for row, count in enumerate(rows):\n            for col in range(count):\n                bounds = (col * fw * scale, row * fh * scale, (col + 1) * fw * scale, (row + 1) * fh * scale)\n                if row >= 4:\n                    diagonal = True\n                    canvas.create_rectangle(*bounds, outline='#55606e', dash=(3, 3), width=1, tags='frame')\n                    continue\n                rects.append((bounds, row, col))\n                chosen = row == selection[1] and col == selection[2]\n                canvas.create_rectangle(*bounds, outline='#ffd35e' if chosen else '#7f96ae', width=3 if chosen else 1, tags='frame')\n        note = ' (\u0441\u0435\u0440\u044b\u0435 \u0441\u0442\u0440\u043e\u043a\u0438 \u2014 \u0434\u0438\u0430\u0433\u043e\u043d\u0430\u043b\u0438 \u0433\u0435\u0440\u043e\u044f, \u0438\u0445 \u0432\u044b\u0431\u0438\u0440\u0430\u0442\u044c \u043d\u0435 \u043d\u0443\u0436\u043d\u043e)' if diagonal else ''\n        caption.config(text=spec['name'] + ' \u2014 \u0449\u0451\u043b\u043a\u043d\u0438\u0442\u0435 \u043d\u0443\u0436\u043d\u044b\u0439 \u043a\u0430\u0434\u0440' + note)\n        draw_view()\n\n    def resized(event):\n        if pending:\n            w.after_cancel(pending.pop())\n        pending.append(w.after(150, display))\n"}], "new": {"tests/test_flatten.py": "import unittest\n\nfrom PIL import Image\n\nfrom editor.preview_scale import flatten, BACKGROUND\n\n\nclass Flatten(unittest.TestCase):\n    def test_transparent_becomes_background(self):\n        image = Image.new('RGBA', (2, 1), (255, 0, 0, 0))\n        image.putpixel((1, 0), (10, 200, 30, 255))\n        flat = flatten(image)\n        self.assertEqual(flat.mode, 'RGB')\n        self.assertEqual(flat.getpixel((0, 0)), BACKGROUND)\n        self.assertEqual(flat.getpixel((1, 0)), (10, 200, 30))\n\n    def test_half_transparent_is_blended(self):\n        flat = flatten(Image.new('RGBA', (1, 1), (255, 255, 255, 128)))\n        self.assertTrue(all(BACKGROUND[i] < flat.getpixel((0, 0))[i] < 255 for i in range(3)))\n\n    def test_accepts_rgb_input(self):\n        self.assertEqual(flatten(Image.new('RGB', (1, 1), (1, 2, 3))).getpixel((0, 0)), (1, 2, 3))\n\n\nif __name__ == '__main__':\n    unittest.main()\n"}}''')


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
    backup = os.path.join(root, '_backup_patch54_' + time.strftime('%Y%m%d_%H%M%S'))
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
