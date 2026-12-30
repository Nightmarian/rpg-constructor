import os
import json
import time
import copy
import math
from pathlib import Path
from datetime import datetime
from tkinter import filedialog, simpledialog, messagebox
from PIL import Image
from project import storage
from project.schema import validate
from engine.scene import Scene
from engine.world import World
from engine.player import Player
from editor import assets_ui, conditions, settings, export_ui, map_tools
from support.i18n import _

def map_from_image(source, tile):
    im = Image.open(source).convert('RGB')
    w, h = im.size
    return dict(width=math.ceil(w / tile), height=math.ceil(h / tile), tile_size=tile, image=str(Path(source).resolve()), image_size=[w, h], spawn=[w / 2, h / 2], blocked=[], events=[], objects=[])

def show_map(a, status=None):
    a.scene = Scene(a.root, a.project)
    a.world = World(a.root, a.project)
    a.world.player = Player(a.world.map['spawn'])
    a.playing = False
    a.take = None
    a.selected = None
    a.selected_object = None
    a.dirty = True
    a.refresh_maps()
    a.fit()
    if status:
        a.status.set(status)

def confirm_discard(a):
    if not a.dirty:
        return True
    answer = messagebox.askyesnocancel(_('Изменения'), _('Сохранить изменения в проекте?'), parent=a.window)
    if answer is None:
        return False
    if answer:
        perform(a, 'save')
        return not a.dirty
    try:
        storage.save(a.root / 'projects' / 'recovery.json', a.project)
    except Exception:
        a.log.exception('Cannot write recovery copy')
    return True


def ask_origin(a):
    import tkinter as tk
    from tkinter import ttk
    from support import i18n
    titles = [('ru', 'Русский'), ('uk', 'Українська'), ('en', 'English')]
    try:
        for code, title in i18n.language_titles():
            if code not in dict(titles):
                titles.append((code, title))
    except Exception:
        pass
    start = dict(titles).get(i18n._state.get('language'), titles[0][1])
    win = tk.Toplevel(a.window)
    win.title(_('Язык оригинала'))
    win.transient(a.window)
    win.resizable(False, False)
    ttk.Label(win, text=_('На каком языке вы пишете тексты игры?'), padding=10).pack()
    var = tk.StringVar(value=start)
    ttk.Combobox(win, textvariable=var, values=[t for _c, t in titles], state='readonly', width=28).pack(padx=10)
    result = []

    def ok():
        result.append(var.get())
        win.destroy()

    row = ttk.Frame(win, padding=10)
    row.pack()
    ttk.Button(row, text='OK', command=ok).pack(side='left', padx=4)
    ttk.Button(row, text=_('Отмена'), command=win.destroy).pack(side='left', padx=4)
    win.grab_set()
    win.wait_window()
    if not result:
        return None
    for code, title in titles:
        if title == result[0]:
            return code
    return None


def perform(a, name):
    if a.job:
        if name == 'quit':
            a.job.cancel.set()
            a.status.set(_('Отмена экспорта; закройте после завершения'))
        return
    if a.recording and name not in ('stop', 'quit', 'logs'):
        a.status.set(_('Сначала Стоп'))
        return
    if name in ('open', 'demo'):
        if not confirm_discard(a):
            return
        path = str(a.root / 'assets' / 'demo_project.json') if name == 'demo' else filedialog.askopenfilename(parent=a.window, filetypes=[(_('Проект'), '*.json')])
        if not path:
            return
        p = storage.load(path, a.root)
        scene = Scene(a.root, p)
        a.project = p
        a.scene = scene
        a.world = World(a.root, p)
        a.playing = False
        a.take = None
        a.dirty = name == 'demo'
        a.selected = None
        if name == 'open':
            a.path = Path(path)
            if json.loads(Path(path).read_text(encoding='utf-8')).get('format_version', 0) < 8:
                stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                a.path = a.path.with_name(a.path.stem + '_090_' + stamp + '.json')
                a.dirty = True
                a.status.set(_('Преобразовано. Сохранение в новый файл: {0}').format(a.path.name))
        else:
            a.path = a.root / 'projects' / ('demo_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.json')
        a.refresh_maps()
        a.fit()
        a.log.info('Loaded %s format=8', path)
    elif name == 'new_project':
        if not confirm_discard(a):
            return
        key = simpledialog.askstring(_('Новый проект'), _('Имя первой локации:'), initialvalue=_('Локация 1'), parent=a.window)
        if not key or not key.strip():
            return
        key = key.strip()
        origin = ask_origin(a)
        if not origin:
            return
        source = filedialog.askopenfilename(parent=a.window, title=_('Фон первой локации'), filetypes=[(_('Фон'), '*.png *.jpg *.jpeg *.webp')])
        if not source:
            return
        tile = simpledialog.askinteger(_('Клетка'), _('Размер клетки:'), initialvalue=128, minvalue=1, parent=a.window)
        if tile is None:
            return
        template = storage.load(str(a.root / 'assets' / 'demo_project.json'), a.root)
        p = map_tools.empty_project(template, key, map_from_image(source, tile))
        validate(p)
        p['main_language'] = origin
        a.project = p
        a.event_clip = None
        a.path = a.root / 'projects' / ('project_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.json')
        show_map(a, _('Создан пустой проект. Добавьте события и сохраните его.'))
        a.log.info('New empty project %s', a.path)
    elif name in ('save', 'save_as'):
        path = a.path
        if name == 'save_as':
            value = filedialog.asksaveasfilename(parent=a.window, defaultextension='.json', filetypes=[(_('Проект'), '*.json')])
            if not value:
                return
            path = Path(value)
        storage.save(path, a.project)
        a.path = path
        a.dirty = False
        a.status.set(_('Сохранено'))
        a.log.info('Saved %s', path)
    elif name in ('add_map', 'background'):
        key = simpledialog.askstring(_('Локация'), _('Уникальное имя:'), parent=a.window) if name == 'add_map' else a.world.map_id
        if not key:
            return
        if name == 'add_map' and key in a.project['maps']:
            raise ValueError('Map exists')
        source = filedialog.askopenfilename(parent=a.window, filetypes=[(_('Фон'), '*.png *.jpg *.jpeg *.webp')])
        if not source:
            return
        tile = simpledialog.askinteger(_('Клетка'), _('Размер клетки:'), initialvalue=128, minvalue=1, parent=a.window)
        if tile is None:
            return
        if name == 'background' and (not messagebox.askyesno(_('Замена'), _('Удалить события и разметку текущей карты при замене?'), parent=a.window)):
            return
        im = Image.open(source).convert('RGB')
        w, h = im.size
        a.project['maps'][key] = dict(width=math.ceil(w / tile), height=math.ceil(h / tile), tile_size=tile, image=str(Path(source).resolve()), image_size=[w, h], spawn=[w / 2, h / 2], blocked=[], events=[], objects=[])
        a.reload_scene()
        a.world.map_id = key
        a.world.player = Player([w / 2, h / 2])
        a.world.dialogue = []
        a.world.pending = []
        a.take = None
        a.playing = False
        a.dirty = True
        a.refresh_maps()
        a.fit()
    elif name == 'rename_map':
        old = a.world.map_id
        new = simpledialog.askstring(_('Переименовать локацию'), _('Новое имя локации «{0}»:').format(old), initialvalue=old, parent=a.window)
        if new is None or new.strip() == old:
            return
        try:
            changed = map_tools.rename_map(a.project, old, new)
        except ValueError as exc:
            messagebox.showerror(_('Локация'), str(exc), parent=a.window)
            return
        new = new.strip()
        show_map(a, _('Локация «{0}» переименована в «{1}»{2}').format(old, new, _('; обновлено переходов: {0}').format(str(changed)) if changed else ''))
        a.world.map_id = new
        a.world.player = Player(a.world.map['spawn'])
        a.refresh_maps()
        a.fit()
    elif name == 'delete_map':
        key = a.world.map_id
        if len(a.project['maps']) <= 1:
            messagebox.showinfo(_('Локация'), _('Нужна хотя бы одна локация. Последнюю удалить нельзя.'), parent=a.window)
            return
        total, where = map_tools.links_to(a.project, key)
        text = _('Удалить локацию «{0}» вместе со всеми её событиями?').format(key)
        if total:
            text += _('\n\nНа неё ссылаются команды перехода ({0}) в локациях: {1}.\nЭти команды перехода тоже будут удалены.').format(str(total), ', '.join(where))
        if not messagebox.askyesno(_('Удалить локацию'), text, parent=a.window):
            return
        removed = map_tools.delete_map(a.project, key, drop_links=True)
        show_map(a, _('Локация «{0}» удалена{1}').format(key, _('; убрано переходов: {0}').format(str(removed)) if removed else ''))
    elif name == 'map_music':
        from editor.map_music_ui import show as map_music
        map_music(a)
    elif name == 'fit':
        a.fit()
    elif name == 'settings':
        settings.show(a)
    elif name == 'dialogue_style':
        from editor import dialogue_ui
        dialogue_ui.show(a)
    elif name == 'switches':
        conditions.manage(a, a.project)
        a.dirty = True
    elif name == 'import':
        assets_ui.import_image(a, a.project)
        a.reload_scene()
    elif name == 'hero_size':
        from editor.graphics_ui import edit
        edit(a, a.project, a.project['hero'])
        a.reload_scene()
        a.dirty = True
    elif name == 'hero':
        result = assets_ui.choose(a, a.project, a.project['hero'], characters_only=True)
        if result:
            a.project['hero'] = result[0]
            a.dirty = True
        a.reload_scene()
    elif name == 'play':
        a.playing = not a.playing
        a.keys.clear()
    elif name == 'reset':
        a.world = World(a.root, a.project)
        a.refresh_maps()
        a.status.set(_('Общие и локальные состояния сброшены'))
    elif name == 'delete_event':
        a.delete_selected()
    elif name == 'record':
        a.samples = [a.world.snapshot(0.0)]
        a.record_start = time.perf_counter()
        a.recording = True
        a.playing = True
        a.take = None
        a.log.info('Capture started')
    elif name == 'stop':
        if not a.recording:
            return
        a.samples.append(a.world.snapshot(time.perf_counter() - a.record_start))
        a.recording = False
        a.playing = False
        a.keys.clear()
        a.take = (copy.deepcopy(a.samples), copy.deepcopy(a.project), copy.copy(a.scene))
        path = a.root / 'recordings' / datetime.now().strftime('take_%Y%m%d_%H%M%S_%f.json')
        path.write_text(json.dumps(dict(take_version=4, project=a.project, samples=a.samples), ensure_ascii=False), encoding='utf-8')
        a.status.set(_('Дубль готов: MP4'))
        a.log.info('Capture saved %s', path)
    elif name == 'export':
        export_ui.start(a)
    elif name == 'log':
        a.show_log()
    elif name in ('logs', 'videos'):
        os.startfile(str(a.log_path.parent if name == 'logs' else a.root / 'recordings'))
    elif name == 'test':
        raise RuntimeError('Intentional diagnostics test')
    elif name == 'help':
        os.startfile(str(a.root / 'README_RU.md'))
    elif name == 'quit':
        if a.recording:
            perform(a, 'stop')
        if a.take and (not messagebox.askyesno(_('Выход'), _('Дубль только в текущем сеансе. Выйти?'), parent=a.window)):
            return
        if not confirm_discard(a):
            return
        a.running = False
        a.window.destroy()
