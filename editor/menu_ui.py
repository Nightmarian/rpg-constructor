import tkinter as tk
from tkinter import ttk, filedialog, colorchooser, messagebox
from PIL import Image, ImageTk
from editor.modal import wait
from editor.scroll_panel import ScrollPanel, fit_dialog
from engine.menu import play_file
from engine.menu_view import MenuView, composite
from project.menu_config import ensure, stack, BUTTONS

SCREENS = {'title': 'Главное меню', 'pause': 'Пауза', 'slots': 'Окно слотов (сохранить / загрузить)', 'settings': 'Настройки: главная', 'audio': 'Настройки: звук', 'video': 'Настройки: экран', 'keys': 'Настройки: управление'}
FIT_NAMES = {'auto': 'Авто', 'fit': 'Вписать целиком', 'cover': 'Заполнить экран', 'stretch': 'Растянуть'}
COLOR_NAMES = [('text', 'Текст'), ('text_hover', 'Текст выбранной кнопки'), ('button', 'Кнопка'), ('button_hover', 'Выбранная кнопка'), ('border', 'Рамка'), ('disabled', 'Недоступная кнопка')]
IMAGES = [('Картинки', '*.png *.webp *.jpg *.jpeg *.bmp *.gif'), ('Все файлы', '*.*')]
SOUNDS = [('Звуки', '*.wav *.ogg *.mp3'), ('Все файлы', '*.*')]
SAMPLE_SLOTS = [dict(title='1. Комната', sub='19.12.2026 14:03', thumb=None, enabled=True, empty=False, chosen=True)] + [dict(title='%d. Пусто' % n, sub='', thumb=None, enabled=True, empty=True) for n in range(2, 7)]


def ranged(lo, hi, integer=False):
    def cast(text):
        value = float(str(text).replace(',', '.'))
        if not lo <= value <= hi:
            raise ValueError('range')
        return int(round(value)) if integer else value
    return cast


def put(target, key):
    return lambda value: target.__setitem__(key, value)


def open_editor(a):
    if a.playing or a.job:
        return
    cfg = ensure(a.project)
    view = MenuView(a.root, a.project)
    win = tk.Toplevel(a.window)
    win.title('Меню игры — редактор, версия 3')
    fit_dialog(win, 1280, 800)
    out_w, out_h = a.project['output_size']
    pw = 680
    ph = round(pw * out_h / out_w)
    state = dict(screen='title', index=0, drag=False, photo=None, job=None, items=[])
    loading = [False]

    footer = ttk.Frame(win, padding=8)
    footer.pack(side='bottom', fill='x')
    left = ttk.Frame(win, padding=8)
    left.pack(side='left', fill='y')
    book = ttk.Notebook(win)
    book.pack(side='left', fill='both', expand=True, padx=8, pady=8)
    tabs = {}
    for tab_key, tab_name in (('main', 'Общее'), ('style', 'Фон и кнопки'), ('text', 'Текст'), ('sound', 'Звук и музыка'), ('cursor', 'Курсор'), ('button', 'Выбранная кнопка')):
        frame = ttk.Frame(book, padding=6)
        book.add(frame, text=tab_name)
        tabs[tab_key] = frame

    top = ttk.Frame(left)
    top.pack(fill='x', pady=(0, 6))
    ttk.Label(top, text='Экран:').pack(side='left')
    screen_var = tk.StringVar(value=SCREENS['title'])
    combo = ttk.Combobox(top, textvariable=screen_var, values=list(SCREENS.values()), state='readonly', width=38)
    combo.pack(side='left', padx=6)
    canvas = tk.Canvas(left, width=pw, height=ph, bg='#161a22', highlightthickness=1)
    canvas.pack()
    shot = canvas.create_image(0, 0, anchor='nw')
    hint = ttk.Label(left, text='Нажмите на кнопку в превью, чтобы выбрать. Перетащите мышью, чтобы переместить. Точные значения справа.', wraplength=pw, justify='left')
    hint.pack(anchor='w', pady=6)

    def touch():
        a.dirty = True
        if state['job'] is not None:
            win.after_cancel(state['job'])
        state['job'] = win.after(60, redraw)

    def button():
        screen = state['screen']
        if screen not in ('title', 'pause'):
            return None
        items = cfg['screens'][screen]
        return items[state['index']] if 0 <= state['index'] < len(items) else None

    def redraw():
        state['job'] = None
        screen = state['screen']
        items = view.items(screen, SAMPLE_SLOTS if screen == 'slots' else None, everything=True)
        state['items'] = items
        index = min(state['index'], len(items) - 1) if screen in ('title', 'pause') else 0
        image = view.render(items, index, (pw, ph), screen != 'pause', view.heading(screen), '')
        if screen == 'pause':
            base = Image.new('RGBA', (pw, ph), (74, 88, 112, 255))
            base.alpha_composite(image)
            image = base
        sprite = view.cursor((pw, ph))
        if sprite is not None:
            cursor_image, hot = sprite
            image = image.copy()
            composite(image, cursor_image, round(pw * 0.62) - hot[0], round(ph * 0.5) - hot[1])
        state['photo'] = ImageTk.PhotoImage(image.convert('RGB'))
        canvas.itemconfig(shot, image=state['photo'])

    def entry(parent, label, get, set_, cast=str, width=24):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=2)
        ttk.Label(row, text=label, width=28).pack(side='left')
        var = tk.StringVar(value=str(get()))

        def write(*_):
            if loading[0]:
                return
            try:
                set_(cast(var.get()))
            except (ValueError, TypeError):
                return
            touch()
        var.trace_add('write', write)
        ttk.Entry(row, textvariable=var, width=width).pack(side='left')
        return var

    def check(parent, label, get, set_):
        var = tk.BooleanVar(value=bool(get()))

        def write(*_):
            if loading[0]:
                return
            set_(bool(var.get()))
            touch()
        var.trace_add('write', write)
        ttk.Checkbutton(parent, text=label, variable=var).pack(anchor='w', pady=2)
        return var

    def pick(parent, label, get, set_, types, sound=False):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=2)
        ttk.Label(row, text=label, width=28).pack(side='left')
        var = tk.StringVar(value=get())

        def choose():
            path = filedialog.askopenfilename(parent=win, filetypes=types)
            if path:
                var.set(path)

        def write(*_):
            if loading[0]:
                return
            set_(var.get())
            view.clear()
            touch()
        var.trace_add('write', write)
        ttk.Entry(row, textvariable=var, width=18, state='readonly').pack(side='left')
        ttk.Button(row, text='…', width=3, command=choose).pack(side='left', padx=2)
        ttk.Button(row, text='✕', width=3, command=lambda: var.set('')).pack(side='left')
        if sound:
            ttk.Button(row, text='▶', width=3, command=lambda: play_file(var.get())).pack(side='left', padx=2)
        return var

    keep = []

    def color(parent, label, get, set_):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=2)
        ttk.Label(row, text=label, width=28).pack(side='left')
        image = tk.PhotoImage(width=60, height=16)
        keep.append(image)

        def paint(value):
            try:
                image.put(value, to=(0, 0, 60, 16))
            except tk.TclError:
                pass
        paint(get())

        def choose():
            picked = colorchooser.askcolor(color=get(), parent=win)
            if picked and picked[1]:
                set_(picked[1])
                paint(picked[1])
                button.config(text=picked[1])
                touch()
        button = ttk.Button(row, image=image, text=get(), compound='left', width=14, command=choose)
        button.pack(side='left')
        return button

    def section(title, tab):
        box = ttk.LabelFrame(tabs[tab], text=title, padding=8)
        box.pack(fill='x', padx=8, pady=6)
        return box

    box = section('Общее', 'main')
    check(box, 'Показывать меню в игре (главное при запуске, пауза по Esc)', lambda: cfg['enabled'], put(cfg, 'enabled'))
    entry(box, 'Название игры', lambda: cfg['title']['text'], put(cfg['title'], 'text'))
    entry(box, 'Заголовок паузы', lambda: cfg['pause_title'], put(cfg, 'pause_title'))
    entry(box, 'Размер названия', lambda: cfg['title']['size'], put(cfg['title'], 'size'), ranged(8, 400, True))
    entry(box, 'Название: X, %', lambda: round(cfg['title']['x'] * 100, 1), lambda v: cfg['title'].__setitem__('x', v / 100), ranged(-100, 200))
    entry(box, 'Название: Y, %', lambda: round(cfg['title']['y'] * 100, 1), lambda v: cfg['title'].__setitem__('y', v / 100), ranged(-100, 200))
    color(box, 'Цвет названия', lambda: cfg['title']['color'], put(cfg['title'], 'color'))
    pick(box, 'Шрифт меню (ttf / otf)', lambda: cfg['font'], put(cfg, 'font'), [('Шрифты', '*.ttf *.otf'), ('Все файлы', '*.*')])
    entry(box, 'Размер текста кнопок', lambda: cfg['font_size'], put(cfg, 'font_size'), ranged(6, 200, True))
    entry(box, 'Затемнение при паузе, %', lambda: round(cfg['pause_dim'] * 100), lambda v: cfg.__setitem__('pause_dim', v / 100), ranged(0, 100))

    box = section('Фон главного меню', 'style')
    pick(box, 'Картинка', lambda: cfg['background']['file'], put(cfg['background'], 'file'), IMAGES)
    color(box, 'Цвет фона', lambda: cfg['background']['color'], put(cfg['background'], 'color'))
    row = ttk.Frame(box)
    row.pack(fill='x', pady=2)
    ttk.Label(row, text='Размещение', width=28).pack(side='left')
    fit_var = tk.StringVar(value=FIT_NAMES.get(cfg['background']['fit'], FIT_NAMES['auto']))
    ttk.Combobox(row, textvariable=fit_var, values=list(FIT_NAMES.values()), state='readonly', width=22).pack(side='left')
    fit_var.trace_add('write', lambda *_: (cfg['background'].__setitem__('fit', next((k for k, v in FIT_NAMES.items() if v == fit_var.get()), 'auto')), touch()))

    box = section('Стиль кнопок', 'style')
    for key, label in COLOR_NAMES:
        color(box, label, lambda key=key: cfg['colors'][key], put(cfg['colors'], key))
    entry(box, 'Скругление', lambda: cfg['button_style']['radius'], put(cfg['button_style'], 'radius'), ranged(0, 200, True))
    entry(box, 'Толщина рамки', lambda: cfg['button_style']['border'], put(cfg['button_style'], 'border'), ranged(0, 40, True))
    entry(box, 'Непрозрачность, %', lambda: round(cfg['button_style']['opacity'] * 100), lambda v: cfg['button_style'].__setitem__('opacity', v / 100), ranged(0, 100))

    def text_style(title, key):
        st = cfg[key]
        box = section(title, 'text')
        entry(box, 'Окантовка, px', lambda: st['outline'], put(st, 'outline'), ranged(0, 30))
        color(box, 'Цвет окантовки', lambda: st['outline_color'], put(st, 'outline_color'))
        entry(box, 'Тень: смещение, px', lambda: st['shadow'], put(st, 'shadow'), ranged(0, 60))
        entry(box, 'Тень: размытие, px', lambda: st['shadow_blur'], put(st, 'shadow_blur'), ranged(0, 40))
        color(box, 'Цвет тени', lambda: st['shadow_color'], put(st, 'shadow_color'))
        entry(box, 'Тень: непрозрачность, %', lambda: round(st['shadow_opacity'] * 100), lambda v: st.__setitem__('shadow_opacity', v / 100), ranged(0, 100))
    text_style('Текст кнопок и надписей', 'text_style')
    text_style('Название игры и заголовки', 'title_style')
    ttk.Label(tabs['text'], text='Размер и цвета текста кнопок — на вкладках «Общее» и «Фон и кнопки». Смещение 0 выключает тень, окантовка 0 выключает обводку.', wraplength=430, justify='left').pack(anchor='w', padx=8, pady=4)

    box = section('Звуки интерфейса', 'sound')
    pick(box, 'Наведение на кнопку', lambda: cfg['sounds']['hover'], put(cfg['sounds'], 'hover'), SOUNDS, True)
    pick(box, 'Нажатие', lambda: cfg['sounds']['click'], put(cfg['sounds'], 'click'), SOUNDS, True)
    pick(box, 'Назад', lambda: cfg['sounds']['back'], put(cfg['sounds'], 'back'), SOUNDS, True)
    pick(box, 'Загрузка сохранения', lambda: cfg['sounds']['load'], put(cfg['sounds'], 'load'), SOUNDS, True)
    pick(box, 'Сохранение', lambda: cfg['sounds']['save'], put(cfg['sounds'], 'save'), SOUNDS, True)

    box = section('Музыка меню', 'sound')
    pick(box, 'Главное меню (повтор)', lambda: cfg['music'], put(cfg, 'music'), SOUNDS)
    pick(box, 'Пауза (повтор)', lambda: cfg['music_pause'], put(cfg, 'music_pause'), SOUNDS)
    ttk.Label(box, text='Музыка играет, пока открыто меню, и затихает при начале игры. Громкость — в настройках игры (Звук → Музыка меню).', wraplength=420, justify='left').pack(anchor='w', pady=4)

    box = section('Курсор мыши', 'cursor')
    pick(box, 'Картинка курсора', lambda: cfg['cursor']['file'], put(cfg['cursor'], 'file'), IMAGES)
    entry(box, 'Точка клика X', lambda: cfg['cursor']['hotspot'][0], lambda v: cfg['cursor']['hotspot'].__setitem__(0, v), ranged(-2000, 2000, True))
    entry(box, 'Точка клика Y', lambda: cfg['cursor']['hotspot'][1], lambda v: cfg['cursor']['hotspot'].__setitem__(1, v), ranged(-2000, 2000, True))
    entry(box, 'Масштаб', lambda: cfg['cursor']['scale'], put(cfg['cursor'], 'scale'), ranged(0.1, 8))

    selected_box = section('Выбранная кнопка', 'button')
    note = ttk.Label(selected_box, text='', wraplength=420, justify='left')
    note.pack(anchor='w')
    fields = ttk.Frame(selected_box)
    fields.pack(fill='x')
    name = tk.StringVar()
    pos = dict(x=tk.StringVar(), y=tk.StringVar(), w=tk.StringVar(), h=tk.StringVar())
    image_var = tk.StringVar()
    hover_var = tk.StringVar()
    visible_var = tk.BooleanVar(value=True)

    def set_button(key, value):
        item = button()
        if item is not None and not loading[0]:
            item[key] = value
            touch()

    def line(label, var, cast, key, scale=None):
        row = ttk.Frame(fields)
        row.pack(fill='x', pady=2)
        ttk.Label(row, text=label, width=28).pack(side='left')
        ttk.Entry(row, textvariable=var, width=24).pack(side='left')

        def write(*_):
            if loading[0]:
                return
            try:
                value = cast(var.get())
            except (ValueError, TypeError):
                return
            set_button(key, value / scale if scale else value)
        var.trace_add('write', write)

    line('Текст', name, lambda s: s[:60], 'text')
    line('Центр X, %', pos['x'], ranged(-50, 150), 'x', 100)
    line('Центр Y, %', pos['y'], ranged(-50, 150), 'y', 100)
    line('Ширина, % экрана', pos['w'], ranged(2, 200), 'w', 100)
    line('Высота, % экрана', pos['h'], ranged(2, 200), 'h', 100)

    def file_line(label, var, key):
        row = ttk.Frame(fields)
        row.pack(fill='x', pady=2)
        ttk.Label(row, text=label, width=28).pack(side='left')
        ttk.Entry(row, textvariable=var, width=18, state='readonly').pack(side='left')

        def choose():
            path = filedialog.askopenfilename(parent=win, filetypes=IMAGES)
            if path:
                var.set(path)
        ttk.Button(row, text='…', width=3, command=choose).pack(side='left', padx=2)
        ttk.Button(row, text='✕', width=3, command=lambda: var.set('')).pack(side='left')

        def write(*_):
            if not loading[0]:
                view.clear()
                set_button(key, var.get())
        var.trace_add('write', write)

    file_line('Картинка кнопки', image_var, 'image')
    file_line('Картинка при наведении', hover_var, 'image_hover')
    visible_row = ttk.Checkbutton(fields, text='Показывать кнопку в игре', variable=visible_var)
    visible_row.pack(anchor='w', pady=2)
    visible_var.trace_add('write', lambda *_: set_button('visible', bool(visible_var.get())))

    def load_button():
        item = button()
        loading[0] = True
        try:
            if item is None:
                note.config(text='В этом окне выбирать и двигать нечего: строки расставляются автоматически, оформление берётся из стиля кнопок.')
                fields.pack_forget()
            else:
                note.config(text='')
                fields.pack(fill='x', before=reset_btn)
                name.set(item['text'])
                for key in ('x', 'y', 'w', 'h'):
                    pos[key].set(str(round(item[key] * 100, 1)))
                image_var.set(item.get('image', ''))
                hover_var.set(item.get('image_hover', ''))
                visible_var.set(item.get('visible', True))
        finally:
            loading[0] = False

    def reset_screen():
        screen = state['screen']
        if screen not in ('title', 'pause'):
            return
        if messagebox.askyesno('Сброс', 'Вернуть кнопки этого экрана к начальным (текст и положение)?', parent=win):
            cfg['screens'][screen] = stack(screen)
            state['index'] = 0
            a.dirty = True
            load_button()
            redraw()
    reset_btn = ttk.Button(selected_box, text='Сбросить кнопки этого экрана', command=reset_screen)
    reset_btn.pack(anchor='w', pady=6)

    def change_screen(*_):
        state['screen'] = next((k for k, v in SCREENS.items() if v == screen_var.get()), 'title')
        state['index'] = 0
        load_button()
        redraw()
    combo.bind('<<ComboboxSelected>>', change_screen)

    def press(event):
        items = state['items']
        index = view.hit(items, (event.x, event.y), (pw, ph))
        if index is not None and state['screen'] in ('title', 'pause'):
            state['index'] = index
            state['drag'] = True
            book.select(tabs['button'])
            load_button()
            redraw()

    def drag(event):
        item = button()
        if not state['drag'] or item is None:
            return
        x = min(1.0, max(0.0, event.x / pw))
        y = min(1.0, max(0.0, event.y / ph))
        if abs(x - 0.5) < 0.012:
            x = 0.5
        item['x'] = round(x, 4)
        item['y'] = round(y, 4)
        loading[0] = True
        pos['x'].set(str(round(x * 100, 1)))
        pos['y'].set(str(round(y * 100, 1)))
        loading[0] = False
        touch()

    def release(event):
        state['drag'] = False
    canvas.bind('<Button-1>', press)
    canvas.bind('<B1-Motion>', drag)
    canvas.bind('<ButtonRelease-1>', release)

    ttk.Button(footer, text='Закрыть', command=win.destroy).pack(side='right', padx=6)
    ttk.Label(footer, text='Изменения применяются сразу. Не забудьте сохранить проект.').pack(side='left')
    load_button()
    redraw()
    wait(a, win)
