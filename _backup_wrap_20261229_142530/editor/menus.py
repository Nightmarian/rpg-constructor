import tkinter as tk
from tkinter import ttk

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


def change_language(a, path):
    from tkinter import messagebox
    from editor.theme_preferences import save_language
    try:
        save_language(path, a.language_choice.get())
    except (OSError, ValueError):
        a.log.exception('Cannot save editor language')
        return
    messagebox.showinfo('Язык / Language', 'Язык сменится после перезапуска программы.\nThe language will change after the program is restarted.', parent=a.window)


def add_language_menu(a, parent):
    from support.i18n import LANGUAGE_TITLES
    from editor.theme_preferences import load_language
    path = a.root / 'editor_settings.json'
    a.language_choice = tk.StringVar(value=load_language(path))
    sub = tk.Menu(parent, tearoff=False)
    for value, title in LANGUAGE_TITLES:
        sub.add_radiobutton(label=title, value=value, variable=a.language_choice, command=lambda: change_language(a, path))
    parent.add_cascade(label='Язык / Language', menu=sub)


def build(a):
    from editor.play_settings import install
    install(a)
    if not hasattr(a, 'reach_view'):
        a.reach_view = tk.BooleanVar(value=True)
    menu = tk.Menu(a.window)
    a.window.config(menu=menu)
    groups = [('Файл', [('Новый пустой проект…', 'new_project'), ('Новый тестовый проект', 'demo'), ('Открыть…', 'open'), ('Сохранить', 'save'), ('Сохранить как…', 'save_as'), ('Добавить локацию…', 'add_map'), ('Переименовать локацию…', 'rename_map'), ('Удалить локацию…', 'delete_map'), ('Заменить фон…', 'background'), ('Выход', 'quit')]), ('Вид', [('Вписать карту', 'fit'), ('Настройки…', 'settings'), ('Окно диалога…', 'dialogue_style'), ('Журнал', 'log')]), ('Сцена', [('Просмотр / редактор', 'play'), ('Выбрать героя…', 'hero'), ('Общие переключатели…', 'switches'), ('Удалить выбранное событие', 'delete_event'), ('Сбросить исполнение', 'reset')]), ('Ресурсы', [('Добавить графику…', 'import')]), ('Запись', [('Начать исполнение', 'record'), ('Стоп', 'stop'), ('Экспорт MP4…', 'export'), ('Папка записей', 'videos')]), ('Справка', [('Инструкция', 'help'), ('Журналы', 'logs'), ('Тест ошибки', 'test')])]
    for text, items in groups:
        sub = tk.Menu(menu, tearoff=False)
        menu.add_cascade(label=text, menu=sub)
        for label, action in items:
            sub.add_command(label=label, command=lambda name=action: a.action(name))
        if text == 'Файл':
            sub.add_separator()
            sub.add_command(label='Экспортировать игру…', command=lambda: open_game_export(a))
        if text == 'Вид':
            a.view_menu = sub
            sub.add_checkbutton(label='Сетка', variable=a.grid)
            sub.add_checkbutton(label='Разметка (рамки событий)', variable=a.marks)
            sub.add_checkbutton(label='Препятствия', variable=a.obstacles)
            sub.add_checkbutton(label='Рамки досягаемости', variable=a.reach_view)
            sub.add_separator()
            add_language_menu(a, sub)
        if text == 'Сцена':
            sub.add_command(label='Переменные (числа)…', command=lambda: open_variables(a))
            sub.add_command(label='Настройки игры (кадры, видеокарта)…', command=lambda: open_play_settings(a))
            sub.add_command(label='Меню игры (главное, пауза)…', command=lambda: open_menu_editor(a))
            sub.add_command(label='Музыка локации…', command=lambda: a.action('map_music'))
            sub.add_checkbutton(label='Проверять препятствия', variable=a.collisions)
            sub.add_separator()
            sub.add_command(label='Размер события… (или тянуть за угол)', command=lambda: a.event_command('size'))
            sub.add_command(label='Копировать событие (Ctrl+C)', command=lambda: a.event_command('copy'))
            sub.add_command(label='Вставить событие (Ctrl+V)', command=lambda: a.event_command('paste'))
            sub.add_command(label='Дублировать событие (Ctrl+D)', command=lambda: a.event_command('duplicate'))
        if text == 'Ресурсы':
            sub.add_command(label='Управление графикой и героем…', command=lambda: open_profiles(a))
            sub.add_command(label='Аватарки и эмоции…', command=lambda: open_faces(a))
            sub.add_command(label='Крупные спрайты…', command=lambda: open_portraits(a))
            sub.add_command(label='Предметы…', command=lambda: open_items(a))
    bar = ttk.Frame(a.window, padding=5)
    bar.pack(fill='x')
    for label, action in [('Открыть', 'open'), ('Сохранить', 'save'), ('Вписать', 'fit'), ('Настройки', 'settings'), ('Герой…', 'hero'), ('Просмотр', 'play'), ('Записать', 'record'), ('Стоп', 'stop'), ('MP4…', 'export')]:
        ttk.Button(bar, text=label, command=lambda name=action: a.action(name)).pack(side='left', padx=3)
    from editor.ambient import install as install_ambient
    install_ambient(a, bar)
    tools = ttk.Frame(a.window, padding=5)
    tools.pack(fill='x')
    a.map_var = tk.StringVar()
    a.map_box = ttk.Combobox(tools, textvariable=a.map_var, state='readonly', width=14)
    a.map_box.pack(side='left', padx=4)
    a.map_box.bind('<<ComboboxSelected>>', lambda e: a.choose_map())
    for text, value in [('Событие / выбор', 'event'), ('Преграда', 'block'), ('Стереть', 'erase'), ('Старт героя', 'spawn'), ('Простой рычаг', 'lever'), ('Диалог с вариантами', 'choice')]:
        ttk.Radiobutton(tools, text=text, variable=a.tool, value=value).pack(side='left', padx=4)
    ttk.Button(tools, text='Удалить событие', command=lambda: a.action('delete_event')).pack(side='left', padx=6)
