import tkinter as tk
from tkinter import ttk
from support.i18n import _

def open_profiles(a):
    from editor.profiles_ui import manage
    manage(a)

def open_faces(a):
    from editor.faces_ui import show
    show(a)

def open_portraits(a):
    from editor.portraits_ui import show
    show(a)

def open_items(a):
    from editor.items_ui import show
    show(a)

def open_variables(a):
    from editor.conditions import manage_variables
    manage_variables(a, a.project)

def open_menu_editor(a):
    from editor.menu_ui import open_editor
    open_editor(a)

def open_play_settings(a):
    from editor.play_settings import show
    show(a, False)

def open_game_export(a):
    from editor.game_export_ui import show
    show(a)


def open_translations(a):
    from editor.translations_ui import show
    show(a)


def restart(a):
    import subprocess
    import sys
    a.action('quit')
    if a.running:
        return
    if getattr(sys, 'frozen', False):
        command = [sys.executable] + sys.argv[1:]
    else:
        command = [sys.executable, str(a.root / 'main.py')] + sys.argv[1:]
    import os
    env = dict(os.environ)
    for name in list(env):
        if name == '_MEIPASS2' or name.startswith('_PYI'):
            env.pop(name, None)
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    try:
        if getattr(sys, 'frozen', False) and os.name == 'nt':
            import tempfile
            from pathlib import Path
            bat = Path(tempfile.gettempdir()) / ('restart_editor_%d.bat' % os.getpid())
            line = subprocess.list2cmdline(command)
            bat.write_bytes(('@echo off\r\nchcp 65001 >nul\r\nping -n 4 127.0.0.1 >nul\r\n'
                             'cd /d "' + str(a.root) + '"\r\nstart "" ' + line + '\r\ndel "%~f0"\r\n').encode('utf-8'))
            subprocess.Popen(['cmd', '/c', str(bat)], cwd=str(a.root), env=env, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            subprocess.Popen(command, cwd=str(a.root), env=env)
    except OSError:
        a.log.exception('Cannot restart editor')


def change_language(a, path):
    from tkinter import messagebox
    from editor.theme_preferences import save_language
    try:
        save_language(path, a.language_choice.get())
    except (OSError, ValueError):
        a.log.exception('Cannot save editor language')
        return
    text = 'Перезапустить редактор сейчас, чтобы применить язык?\nRestart the editor now to apply the language?'
    if messagebox.askyesno('Язык / Language', text, parent=a.window):
        restart(a)
    else:
        messagebox.showinfo('Язык / Language', 'Язык сменится после перезапуска программы.\nThe language will change after the program is restarted.', parent=a.window)


def load_translation(a, path):
    from tkinter import filedialog, simpledialog
    from support import po_import
    chosen = filedialog.askopenfilename(parent=a.window, title='Загрузить перевод / Load translation', filetypes=[('Translation (.mo, .po)', '*.mo *.po'), ('All files', '*.*')])
    if not chosen:
        return
    try:
        code, count, skipped = po_import.install(a.root, chosen, lambda default: simpledialog.askstring('Язык / Language', 'Код языка (например de) / Language code (e.g. de):', initialvalue=default, parent=a.window))
    except Exception as exc:
        a.log.exception('Cannot load translation')
        messagebox.showerror('Язык / Language', 'Не удалось загрузить перевод / Cannot load translation:\n' + str(exc), parent=a.window)
        return
    messagebox.showinfo('Язык / Language', 'Загружено строк / Strings loaded: %d. Пропущено / Skipped: %d.' % (count, skipped), parent=a.window)
    a.language_choice.set(code)
    change_language(a, path)


def add_language_menu(a, parent):
    from support.i18n import language_titles
    from editor.theme_preferences import load_language
    path = a.root / 'editor_settings.json'
    a.language_choice = tk.StringVar(value=load_language(path))
    sub = tk.Menu(parent, tearoff=False)
    for value, title in language_titles():
        sub.add_radiobutton(label=title, value=value, variable=a.language_choice, command=lambda: change_language(a, path))
    sub.add_separator()
    sub.add_command(label='Загрузить перевод… / Load translation…', command=lambda: load_translation(a, path))
    parent.add_cascade(label='Язык / Language', menu=sub)


def build(a):
    from editor.play_settings import install
    install(a)
    if not hasattr(a, 'reach_view'):
        a.reach_view = tk.BooleanVar(value=True)
    menu = tk.Menu(a.window)
    a.window.config(menu=menu)
    groups = [(_('Файл'), [(_('Новый пустой проект…'), 'new_project'), (_('Новый тестовый проект'), 'demo'), (_('Открыть…'), 'open'), (_('Сохранить'), 'save'), (_('Сохранить как…'), 'save_as'), (_('Добавить локацию…'), 'add_map'), (_('Переименовать локацию…'), 'rename_map'), (_('Удалить локацию…'), 'delete_map'), (_('Заменить фон…'), 'background'), (_('Выход'), 'quit')]), (_('Вид'), [(_('Вписать карту'), 'fit'), (_('Настройки…'), 'settings'), (_('Окно диалога…'), 'dialogue_style'), (_('Журнал'), 'log')]), (_('Сцена'), [(_('Просмотр / редактор'), 'play'), (_('Выбрать героя…'), 'hero'), (_('Общие переключатели…'), 'switches'), (_('Удалить выбранное событие'), 'delete_event'), (_('Сбросить исполнение'), 'reset')]), (_('Ресурсы'), [(_('Добавить графику…'), 'import')]), (_('Запись'), [(_('Начать исполнение'), 'record'), (_('Стоп'), 'stop'), (_('Экспорт MP4…'), 'export'), (_('Папка записей'), 'videos')]), (_('Справка'), [(_('Инструкция'), 'help'), (_('Журналы'), 'logs'), (_('Тест ошибки'), 'test')])]
    for text, items in groups:
        sub = tk.Menu(menu, tearoff=False)
        menu.add_cascade(label=text, menu=sub)
        for label, action in items:
            sub.add_command(label=label, command=lambda name=action: a.action(name))
        if text == _('Файл'):
            sub.add_separator()
            sub.add_command(label=_('Экспортировать игру…'), command=lambda: open_game_export(a))
        if text == _('Вид'):
            a.view_menu = sub
            sub.add_checkbutton(label=_('Сетка'), variable=a.grid)
            sub.add_checkbutton(label=_('Разметка (рамки событий)'), variable=a.marks)
            sub.add_checkbutton(label=_('Препятствия'), variable=a.obstacles)
            sub.add_checkbutton(label=_('Рамки досягаемости'), variable=a.reach_view)
            sub.add_separator()
            add_language_menu(a, sub)
        if text == _('Сцена'):
            sub.add_command(label=_('Переменные (числа)…'), command=lambda: open_variables(a))
            sub.add_command(label=_('Настройки игры (кадры, видеокарта)…'), command=lambda: open_play_settings(a))
            sub.add_command(label=_('Меню игры (главное, пауза)…'), command=lambda: open_menu_editor(a))
            sub.add_command(label=_('Переводы…'), command=lambda: open_translations(a))
            sub.add_command(label=_('Музыка локации…'), command=lambda: a.action('map_music'))
            sub.add_checkbutton(label=_('Проверять препятствия'), variable=a.collisions)
            sub.add_separator()
            sub.add_command(label=_('Размер события… (или тянуть за угол)'), command=lambda: a.event_command('size'))
            sub.add_command(label=_('Копировать событие (Ctrl+C)'), command=lambda: a.event_command('copy'))
            sub.add_command(label=_('Вставить событие (Ctrl+V)'), command=lambda: a.event_command('paste'))
            sub.add_command(label=_('Дублировать событие (Ctrl+D)'), command=lambda: a.event_command('duplicate'))
        if text == _('Ресурсы'):
            sub.add_command(label=_('Управление графикой и героем…'), command=lambda: open_profiles(a))
            sub.add_command(label=_('Аватарки и эмоции…'), command=lambda: open_faces(a))
            sub.add_command(label=_('Крупные спрайты…'), command=lambda: open_portraits(a))
            sub.add_command(label=_('Предметы…'), command=lambda: open_items(a))
    bar = ttk.Frame(a.window, padding=5)
    bar.pack(fill='x')
    for label, action in [(_('Открыть'), 'open'), (_('Сохранить'), 'save'), (_('Вписать'), 'fit'), (_('Настройки'), 'settings'), (_('Герой…'), 'hero'), (_('Просмотр'), 'play'), (_('Записать'), 'record'), (_('Стоп'), 'stop'), ('MP4…', 'export')]:
        ttk.Button(bar, text=label, command=lambda name=action: a.action(name)).pack(side='left', padx=3)
    from editor.ambient import install as install_ambient
    install_ambient(a, bar)
    tools = ttk.Frame(a.window, padding=5)
    tools.pack(fill='x')
    a.map_var = tk.StringVar()
    a.map_box = ttk.Combobox(tools, textvariable=a.map_var, state='readonly', width=14)
    a.map_box.pack(side='left', padx=4)
    a.map_box.bind('<<ComboboxSelected>>', lambda e: a.choose_map())
    for text, value in [(_('Событие / выбор'), 'event'), (_('Преграда'), 'block'), (_('Стереть'), 'erase'), (_('Старт героя'), 'spawn'), (_('Простой рычаг'), 'lever'), (_('Диалог с вариантами'), 'choice')]:
        ttk.Radiobutton(tools, text=text, variable=a.tool, value=value).pack(side='left', padx=4)
    ttk.Button(tools, text=_('Удалить событие'), command=lambda: a.action('delete_event')).pack(side='left', padx=6)
