import tkinter as tk
from tkinter import ttk, filedialog, colorchooser, messagebox
from PIL import Image, ImageTk
from editor.modal import wait
from editor.scroll_panel import ScrollPanel, fit_dialog
from engine.menu import play_file
from engine.menu_view import MenuView, composite
from project.menu_config import ensure, stack, BUTTONS
from support.i18n import _

SCREENS = {'title': _('Главное меню'), 'pause': _('Пауза'), 'slots': _('Окно слотов (сохранить / загрузить)'), 'items': _('Инвентарь (предметы)'), 'settings': _('Настройки: главная'), 'audio': _('Настройки: звук'), 'video': _('Настройки: экран'), 'keys': _('Настройки: управление')}
FIT_NAMES = {'auto': _('Авто'), 'fit': _('Вписать целиком'), 'cover': _('Заполнить экран'), 'stretch': _('Растянуть')}
COLOR_NAMES = [('text', _('Текст')), ('text_hover', _('Текст выбранной кнопки')), ('button', _('Кнопка')), ('button_hover', _('Выбранная кнопка')), ('border', _('Рамка')), ('disabled', _('Недоступная кнопка'))]
IMAGES = [(_('Картинки'), '*.png *.webp *.jpg *.jpeg *.bmp *.gif'), (_('Все файлы'), '*.*')]
SOUNDS = [(_('Звуки'), '*.wav *.ogg *.mp3'), (_('Все файлы'), '*.*')]
SAMPLE_SLOTS = [dict(number=1, title=_('1. Комната'), sub='19.12.2026 14:03', thumb=None, enabled=True, empty=False, chosen=True)] + [dict(number=n, title=_('%d. Пусто') % n, sub='', thumb=None, enabled=True, empty=True) for n in range(2, 7)]
SAMPLE_INV = dict(rows=[dict(id='item_%03d' % n, name=name, count=count, icon='', kind=kind, chosen=n == 1) for n, (name, count, kind) in enumerate([(_('Ржавый ключ'), 1, 'key'), (_('Записка'), 1, 'item'), (_('Конфета'), 3, 'item'), (_('Значок'), 2, 'item'), (_('Зелье'), 5, 'item'), (_('Свиток'), 1, 'item'), (_('Монета'), 9, 'item')], 1)], top=0, total=9, shown=7, desc=dict(name=_('Ржавый ключ'), text=_('Открывает запертую дверь. Здесь показан пример описания предмета.'), extra=_('В наличии: 1. Можно использовать.')))


def sample(screen):
    return SAMPLE_SLOTS if screen == 'slots' else SAMPLE_INV if screen == 'items' else None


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
    win.title(_('Меню игры — редактор, версия 3'))
    fit_dialog(win, 1280, 800)
    out_w, out_h = a.project['output_size']
    pw = 680
    ph = round(pw * out_h / out_w)
    state = dict(screen='title', sel=0, mode=None, photo=None, job=None, items=[], multi={0}, band=None)
    loading = [False]

    footer = ttk.Frame(win, padding=8)
    footer.pack(side='bottom', fill='x')
    left = ttk.Frame(win, padding=8)
    left.pack(side='left', fill='y')
    book = ttk.Notebook(win)
    book.pack(side='left', fill='both', expand=True, padx=8, pady=8)
    tabs = {}
    for tab_key, tab_name in (('main', _('Общее')), ('style', _('Фон и кнопки')), ('text', _('Текст')), ('sound', _('Звук и музыка')), ('cursor', _('Курсор')), ('button', _('Элементы'))):
        frame = ttk.Frame(book, padding=6)
        book.add(frame, text=tab_name)
        tabs[tab_key] = frame

    top = ttk.Frame(left)
    top.pack(fill='x', pady=(0, 6))
    ttk.Label(top, text=_('Экран:')).pack(side='left')
    screen_var = tk.StringVar(value=SCREENS['title'])
    combo = ttk.Combobox(top, textvariable=screen_var, values=list(SCREENS.values()), state='readonly', width=38)
    combo.pack(side='left', padx=6)
    canvas = tk.Canvas(left, width=pw, height=ph, bg='#161a22', highlightthickness=1)
    canvas.pack()
    shot = canvas.create_image(0, 0, anchor='nw')
    hint = ttk.Label(left, text=_('Нажмите на элемент, чтобы выбрать. Несколько элементов: Shift + клик, рамка выделения по пустому месту или Ctrl/Shift в списке «Элементы». Перетаскивание и стрелки двигают всю группу; за угол одной кнопки — размер.'), wraplength=pw, justify='left')
    hint.pack(anchor='w', pady=6)

    def touch():
        a.dirty = True
        if state['job'] is None:
            state['job'] = win.after_idle(redraw)

    class OverrideRef:
        def __init__(self, screen, key, base):
            self.store = cfg.setdefault('overrides', {}).setdefault(screen, {})
            self.key = key
            self.base = base

        def __getitem__(self, name):
            return self.base[name]

        def get(self, name, default=None):
            return self.base.get(name, default)

        def __setitem__(self, name, value):
            self.store.setdefault(self.key, {})[name] = value
            self.base[name] = value

        def __contains__(self, name):
            return name in self.base

    def elements():
        screen = state['screen']
        if screen in ('title', 'pause'):
            head = cfg['title'] if screen == 'title' else cfg['pause_head']
            result = [dict(kind='heading', ref=head, item=head, sub='heading')]
            for b in cfg['screens'][screen]:
                result.append(dict(kind='button', ref=b, item=b, sub='main'))
        else:
            base = view.heading(screen, 'load', True)
            result = [dict(kind='heading', ref=OverrideRef(screen, 'heading', base), item=base, sub='heading')]
            for item in view.items(screen, sample(screen), everything=True):
                key = 'card%d' % ((item['number'] - 1) % 6 + 1) if item.get('kind') == 'card' else item['id']
                result.append(dict(kind='button', ref=OverrideRef(screen, key, item), item=item, sub=item.get('kind', 'button')))
        for item in cfg['labels'].get(screen, []):
            result.append(dict(kind='label', ref=item, item=item, sub='label'))
        return result

    def current():
        items = elements()
        return items[state['sel']] if 0 <= state['sel'] < len(items) else None

    def group():
        items = elements()
        chosen = [items[i] for i in sorted(state['multi']) if 0 <= i < len(items)]
        return chosen if len(chosen) > 1 and state['sel'] in state['multi'] else [current()]

    def list_text(text):
        from support.i18n import current_language
        from engine.menu_words import menu_text
        code = current_language()
        if not isinstance(text, str):
            return text
        return menu_text(a.project, code, text)

    def element_name(el):
        if el['kind'] == 'heading':
            return _('Название: {0}').format(list_text(el['ref']['text']).replace('\n', ' ')[:24])
        if el['kind'] == 'button':
            if el['sub'] == 'card':
                return _('Карточка слота %d') % ((el['item']['number'] - 1) % 6 + 1)
            if el['sub'] == 'stack':
                return _('Строка предмета {0}').format(el['item']['id'][3:])
            if el['sub'] == 'note':
                return {'desc': _('Панель описания'), 'scrollbar': _('Полоса прокрутки')}.get(el['item']['id'], _('Панель'))
            return _('Кнопка: {0}').format(list_text(el['item']['text']))
        return _('Текст: {0}').format(list_text(el['ref']['text']).replace('\n', ' ')[:28])

    def element_rect(el):
        size = (pw, ph)
        if el['kind'] == 'heading':
            return view.heading_rect(dict(text=el['ref']['text'], x=el['ref']['x'], y=el['ref']['y'], size=el['ref']['size']), size)
        if el['kind'] == 'button':
            return view.rects([el['item']], size)[0]
        return view.label_rect(el['ref'], size)

    def redraw():
        state['job'] = None
        screen = state['screen']
        items = view.items(screen, sample(screen), everything=True)
        state['items'] = items
        el = current()
        index = -1
        if el is not None and el['kind'] == 'button':
            if screen in ('title', 'pause'):
                index = next((i for i, b in enumerate(cfg['screens'][screen]) if b is el['ref']), -1)
            else:
                index = next((i for i, b in enumerate(items) if b['id'] == el['item']['id']), -1)
        labels = view.visible_labels(screen)
        from engine import language as game_language
        from support.i18n import current_language
        before = game_language.CURRENT
        mine = current_language()
        game_language.set_current(None if mine == (a.project.get('main_language') or 'ru') else mine)
        try:
            image = view.render(items, index, (pw, ph), screen not in ('pause', 'items'), view.heading(screen), '', True, labels)
        finally:
            game_language.set_current(before)
        if screen in ('pause', 'items'):
            base = Image.new('RGBA', (pw, ph), (74, 88, 112, 255))
            base.alpha_composite(image)
            image = base
        sprite = view.cursor((pw, ph))
        if sprite is not None:
            cursor_image, hot = sprite
            image = image.copy()
            composite(image, cursor_image, round(pw * 0.62) - hot[0], round(ph * 0.5) - hot[1])
        rgb_image = image.convert('RGB')
        if state['photo'] is None:
            state['photo'] = ImageTk.PhotoImage(rgb_image)
            canvas.itemconfig(shot, image=state['photo'])
        else:
            state['photo'].paste(rgb_image)
        canvas.delete('sel')
        if el is not None:
            l, t, r, b = element_rect(el)
            canvas.create_rectangle(l - 2, t - 2, r + 2, b + 2, outline='#ffd35e', width=2, dash=(4, 3), tags='sel')
            if el['kind'] == 'button':
                for hx, hy in ((l, t), (r, t), (l, b), (r, b)):
                    canvas.create_rectangle(hx - 5, hy - 5, hx + 5, hy + 5, fill='#ffd35e', outline='#202020', tags='sel')
        if len(state['multi']) > 1:
            every = elements()
            for i in state['multi']:
                if i != state['sel'] and 0 <= i < len(every):
                    l, t, r, b = element_rect(every[i])
                    canvas.create_rectangle(l - 2, t - 2, r + 2, b + 2, outline='#5ec8ff', width=2, tags='sel')
        if state.get('band'):
            canvas.create_rectangle(*state['band'], outline='#ffffff', dash=(2, 2), tags='sel')

    def entry(parent, label, get, set_, cast=str, width=24):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=2)
        ttk.Label(row, text=label, width=28).pack(side='left')
        var = tk.StringVar(value=str(get()))

        def write(*_ignored):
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

        def write(*_ignored):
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

        def write(*_ignored):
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

    box = section(_('Общее'), 'main')
    check(box, _('Показывать меню в игре (главное при запуске, пауза по Esc)'), lambda: cfg['enabled'], put(cfg, 'enabled'))
    check(box, _('Разрешить сохранение из меню паузы (иначе — только командой в событии)'), lambda: cfg['allow_save'], put(cfg, 'allow_save'))
    entry(box, _('Название игры'), lambda: cfg['title']['text'], put(cfg['title'], 'text'))
    entry(box, _('Размер названия'), lambda: cfg['title']['size'], put(cfg['title'], 'size'), ranged(8, 400, True))
    entry(box, _('Название: X, %'), lambda: round(cfg['title']['x'] * 100, 1), lambda v: cfg['title'].__setitem__('x', v / 100), ranged(-100, 200))
    entry(box, _('Название: Y, %'), lambda: round(cfg['title']['y'] * 100, 1), lambda v: cfg['title'].__setitem__('y', v / 100), ranged(-100, 200))
    color(box, _('Цвет названия'), lambda: cfg['title']['color'], put(cfg['title'], 'color'))
    pick(box, _('Шрифт меню (ttf / otf)'), lambda: cfg['font'], put(cfg, 'font'), [(_('Шрифты'), '*.ttf *.otf'), (_('Все файлы'), '*.*')])
    entry(box, _('Размер текста кнопок'), lambda: cfg['font_size'], put(cfg, 'font_size'), ranged(6, 200, True))
    entry(box, _('Затемнение при паузе, %'), lambda: round(cfg['pause_dim'] * 100), lambda v: cfg.__setitem__('pause_dim', v / 100), ranged(0, 100))

    box = section(_('Переход при запуске игры'), 'main')
    effect_names = {'none': _('Нет'), 'fade': _('Затемнение'), 'flash': _('Белая вспышка'), 'noise': _('Помехи (телевизор)')}
    row = ttk.Frame(box)
    row.pack(fill='x', pady=2)
    ttk.Label(row, text=_('Эффект'), width=28).pack(side='left')
    effect_var = tk.StringVar(value=effect_names.get(cfg['transition']['effect'], _('Затемнение')))
    ttk.Combobox(row, textvariable=effect_var, values=list(effect_names.values()), state='readonly', width=22).pack(side='left')
    effect_var.trace_add('write', lambda *_ignored: (cfg['transition'].__setitem__('effect', next((k for k, v in effect_names.items() if v == effect_var.get()), 'fade')), touch()))
    entry(box, _('Длительность, сек'), lambda: cfg['transition']['duration'], put(cfg['transition'], 'duration'), ranged(0, 10))
    color(box, _('Цвет затемнения'), lambda: cfg['transition']['color'], put(cfg['transition'], 'color'))
    ttk.Label(box, text=_('Эффект играет при новой игре и при загрузке сохранения: экран гаснет, игра подменяется, затем проявляется.'), wraplength=430, justify='left').pack(anchor='w', pady=4)

    box = section(_('Фон главного меню'), 'style')
    pick(box, _('Картинка'), lambda: cfg['background']['file'], put(cfg['background'], 'file'), IMAGES)
    color(box, _('Цвет фона'), lambda: cfg['background']['color'], put(cfg['background'], 'color'))
    row = ttk.Frame(box)
    row.pack(fill='x', pady=2)
    ttk.Label(row, text=_('Размещение'), width=28).pack(side='left')
    fit_var = tk.StringVar(value=FIT_NAMES.get(cfg['background']['fit'], FIT_NAMES['auto']))
    ttk.Combobox(row, textvariable=fit_var, values=list(FIT_NAMES.values()), state='readonly', width=22).pack(side='left')
    fit_var.trace_add('write', lambda *_ignored: (cfg['background'].__setitem__('fit', next((k for k, v in FIT_NAMES.items() if v == fit_var.get()), 'auto')), touch()))

    box = section(_('Стиль кнопок'), 'style')
    for key, label in COLOR_NAMES:
        color(box, label, lambda key=key: cfg['colors'][key], put(cfg['colors'], key))
    entry(box, _('Скругление'), lambda: cfg['button_style']['radius'], put(cfg['button_style'], 'radius'), ranged(0, 200, True))
    entry(box, _('Толщина рамки'), lambda: cfg['button_style']['border'], put(cfg['button_style'], 'border'), ranged(0, 40, True))
    entry(box, _('Непрозрачность, %'), lambda: round(cfg['button_style']['opacity'] * 100), lambda v: cfg['button_style'].__setitem__('opacity', v / 100), ranged(0, 100))

    def text_style(title, key):
        st = cfg[key]
        box = section(title, 'text')
        entry(box, _('Окантовка, px'), lambda: st['outline'], put(st, 'outline'), ranged(0, 30))
        color(box, _('Цвет окантовки'), lambda: st['outline_color'], put(st, 'outline_color'))
        entry(box, _('Тень: смещение, px'), lambda: st['shadow'], put(st, 'shadow'), ranged(0, 60))
        entry(box, _('Тень: размытие, px'), lambda: st['shadow_blur'], put(st, 'shadow_blur'), ranged(0, 40))
        color(box, _('Цвет тени'), lambda: st['shadow_color'], put(st, 'shadow_color'))
        entry(box, _('Тень: непрозрачность, %'), lambda: round(st['shadow_opacity'] * 100), lambda v: st.__setitem__('shadow_opacity', v / 100), ranged(0, 100))
    text_style(_('Текст кнопок и надписей'), 'text_style')
    text_style(_('Название игры и заголовки'), 'title_style')
    ttk.Label(tabs['text'], text=_('Размер и цвета текста кнопок — на вкладках «Общее» и «Фон и кнопки». Смещение 0 выключает тень, окантовка 0 выключает обводку.'), wraplength=430, justify='left').pack(anchor='w', padx=8, pady=4)

    box = section(_('Звуки интерфейса'), 'sound')
    pick(box, _('Наведение на кнопку'), lambda: cfg['sounds']['hover'], put(cfg['sounds'], 'hover'), SOUNDS, True)
    pick(box, _('Нажатие'), lambda: cfg['sounds']['click'], put(cfg['sounds'], 'click'), SOUNDS, True)
    pick(box, _('Назад'), lambda: cfg['sounds']['back'], put(cfg['sounds'], 'back'), SOUNDS, True)
    pick(box, _('Загрузка сохранения'), lambda: cfg['sounds']['load'], put(cfg['sounds'], 'load'), SOUNDS, True)
    pick(box, _('Сохранение'), lambda: cfg['sounds']['save'], put(cfg['sounds'], 'save'), SOUNDS, True)

    box = section(_('Музыка меню'), 'sound')
    pick(box, _('Главное меню (повтор)'), lambda: cfg['music'], put(cfg, 'music'), SOUNDS)
    pick(box, _('Пауза (повтор)'), lambda: cfg['music_pause'], put(cfg, 'music_pause'), SOUNDS)
    ttk.Label(box, text=_('Музыка играет, пока открыто меню, и затихает при начале игры. Громкость — в настройках игры (Звук → Музыка меню).'), wraplength=420, justify='left').pack(anchor='w', pady=4)

    box = section(_('Курсор мыши'), 'cursor')
    pick(box, _('Картинка курсора'), lambda: cfg['cursor']['file'], put(cfg['cursor'], 'file'), IMAGES)
    entry(box, _('Точка клика X'), lambda: cfg['cursor']['hotspot'][0], lambda v: cfg['cursor']['hotspot'].__setitem__(0, v), ranged(-2000, 2000, True))
    entry(box, _('Точка клика Y'), lambda: cfg['cursor']['hotspot'][1], lambda v: cfg['cursor']['hotspot'].__setitem__(1, v), ranged(-2000, 2000, True))
    entry(box, _('Масштаб'), lambda: cfg['cursor']['scale'], put(cfg['cursor'], 'scale'), ranged(0.1, 8))

    box = section(_('Элементы экрана'), 'button')
    note = ttk.Label(box, text='', wraplength=430, justify='left')
    note.pack(anchor='w')
    list_frame = ttk.Frame(box)
    list_frame.pack(fill='x')
    lb = tk.Listbox(list_frame, height=9, exportselection=False, activestyle='none', selectmode='extended')
    lb.pack(fill='x', pady=4)
    actions = ttk.Frame(box)
    actions.pack(fill='x', pady=2)
    form = ttk.LabelFrame(box, text=_('Свойства'), padding=6)
    form.pack(fill='x', pady=6)
    rows = {}
    vars_ = {key: tk.StringVar() for key in ('text', 'x', 'y', 'w', 'h', 'size', 'image', 'image_hover')}
    visible_var = tk.BooleanVar(value=True)
    color_image = tk.PhotoImage(width=60, height=16)
    keep.append(color_image)
    guard = [False]

    def editing_translation():
        from support.i18n import current_language
        mine = current_language()
        main = a.project.get('main_language') or 'ru'
        return mine if mine != main else None

    def shown_value(text):
        code = editing_translation()
        main = a.project.get('main_language') or 'ru'
        if not code and main == 'ru':
            return text
        from engine.menu_words import menu_text
        return menu_text(a.project, code or main, text)

    def get_field(key):
        el = current()
        ref = el['ref']
        if key == 'text':
            return shown_value(ref['text']).replace('\n', '\\n')
        if key in ('x', 'y', 'w', 'h'):
            return str(round(ref[key] * 100, 1))
        return str(ref.get(key, ''))

    def set_field(key, value):
        el = current()
        if el is None or loading[0]:
            return
        ref = el['ref']
        if key == 'text':
            code = editing_translation()
            if code:
                from project import translations as tr
                table = a.project.setdefault('translations', {}).setdefault(code, {})
                if value.strip():
                    table[tr.key(ref['text'])] = value.replace('\\n', '\n')
                else:
                    table.pop(tr.key(ref['text']), None)
                refresh_list(False)
                touch()
                return
            ref['text'] = value.replace('\\n', '\n')
            refresh_list(False)
        else:
            ref[key] = value
        touch()

    def form_row(key, label, cast=None, scale=None, browse=False):
        row = ttk.Frame(form)
        ttk.Label(row, text=label, width=26).pack(side='left')
        var = vars_[key]
        ttk.Entry(row, textvariable=var, width=22, state='readonly' if browse else 'normal').pack(side='left')
        if browse:
            def choose():
                path = filedialog.askopenfilename(parent=win, filetypes=IMAGES)
                if path:
                    var.set(path)
            ttk.Button(row, text='…', width=3, command=choose).pack(side='left', padx=2)
            ttk.Button(row, text='✕', width=3, command=lambda: var.set('')).pack(side='left')

        def write(*_ignored):
            if loading[0]:
                return
            try:
                value = cast(var.get()) if cast else var.get()
            except (ValueError, TypeError):
                return
            if browse:
                view.clear()
            set_field(key, value / scale if scale else value)
        var.trace_add('write', write)
        rows[key] = row

    form_row('text', _('Текст (\\n — новая строка)'))
    form_row('x', _('Центр X, %'), ranged(-50, 150), 100)
    form_row('y', _('Центр Y, %'), ranged(-50, 150), 100)
    form_row('w', _('Ширина, % экрана'), ranged(2, 200), 100)
    form_row('h', _('Высота, % экрана'), ranged(2, 200), 100)
    form_row('size', _('Размер текста'), ranged(6, 400, True))
    form_row('image', _('Картинка кнопки'), browse=True)
    form_row('image_hover', _('Картинка при наведении'), browse=True)
    color_row = ttk.Frame(form)
    ttk.Label(color_row, text=_('Цвет текста'), width=26).pack(side='left')

    def choose_text_color():
        el = current()
        if el is None:
            return
        picked = colorchooser.askcolor(color=el['ref']['color'], parent=win)
        if picked and picked[1]:
            el['ref']['color'] = picked[1]
            paint_color()
            touch()
    color_button = ttk.Button(color_row, image=color_image, text='', compound='left', width=14, command=choose_text_color)
    color_button.pack(side='left')
    rows['color'] = color_row
    visible_row = ttk.Checkbutton(form, text=_('Показывать в игре'), variable=visible_var)
    rows['visible'] = visible_row

    def paint_color():
        el = current()
        if el is not None and 'color' in el['ref']:
            try:
                color_image.put(el['ref']['color'], to=(0, 0, 60, 16))
            except tk.TclError:
                pass
            color_button.config(text=el['ref']['color'])

    def on_visible(*_ignored):
        el = current()
        if el is not None and not loading[0]:
            el['ref']['visible'] = bool(visible_var.get())
            refresh_list(False)
            touch()
    visible_var.trace_add('write', on_visible)

    def fields_for(el):
        if el['kind'] in ('heading', 'label'):
            return ('text', 'x', 'y', 'size', 'color', 'visible')
        sub = el['sub']
        if sub in ('card', 'stack', 'note') or (sub == 'button' and el['item'].get('id') == 'slot_action'):
            return ('x', 'y', 'w', 'h', 'visible')
        if sub in ('slider', 'choice', 'keys'):
            return ('text', 'x', 'y', 'w', 'h', 'visible')
        return ('text', 'x', 'y', 'w', 'h', 'image', 'image_hover', 'visible')

    def load_fields():
        el = current()
        for row in rows.values():
            row.pack_forget()
        if el is None:
            note.config(text='')
            return
        note.config(text='')
        loading[0] = True
        try:
            for key in fields_for(el):
                if key == 'visible':
                    visible_var.set(bool(el['ref'].get('visible', True)))
                elif key == 'color':
                    paint_color()
                else:
                    vars_[key].set(get_field(key))
                rows[key].pack(fill='x', pady=2, anchor='w')
        finally:
            loading[0] = False

    def sync_fields():
        el = current()
        if el is None:
            return
        loading[0] = True
        try:
            for key in ('x', 'y', 'w', 'h'):
                if key in fields_for(el) and vars_[key].get() != get_field(key):
                    vars_[key].set(get_field(key))
        finally:
            loading[0] = False

    def refresh_list(select=True):
        guard[0] = True
        try:
            lb.delete(0, 'end')
            for el in elements():
                lb.insert('end', ('[x] ' if el['ref'].get('visible', True) else '[  ] ') + element_name(el))
            if lb.size() and 0 <= state['sel'] < lb.size():
                lb.selection_clear(0, 'end')
                for i in state['multi'] | {state['sel']}:
                    if 0 <= i < lb.size():
                        lb.selection_set(i)
        finally:
            guard[0] = False

    def select(index, keep=False):
        state['sel'] = index
        if not keep:
            state['multi'] = {index}
        refresh_list()
        load_fields()
        redraw()

    def on_list(event):
        if guard[0]:
            return
        picked = lb.curselection()
        if not picked:
            return
        state['multi'] = set(picked)
        if state['sel'] not in picked:
            state['sel'] = picked[0]
        load_fields()
        redraw()
    lb.bind('<<ListboxSelect>>', on_list)

    def toggle_visible():
        el = current()
        if el is None:
            return
        value = not el['ref'].get('visible', True)
        for member in group():
            if member is not None:
                member['ref']['visible'] = value
        refresh_list()
        load_fields()
        touch()

    def add_label():
        screen = state['screen']
        cfg['labels'].setdefault(screen, []).append(dict(text=_('Новый текст'), x=0.5, y=0.9, size=24, color='#ffffff', visible=True))
        select(len(elements()) - 1)
        a.dirty = True

    def delete_label():
        el = current()
        if el is None or el['kind'] != 'label':
            messagebox.showinfo(_('Удаление'), _('Удалять можно только добавленные тексты. Кнопки и название можно скрыть.'), parent=win)
            return
        cfg['labels'][state['screen']].remove(el['ref'])
        state['sel'] = max(0, state['sel'] - 1)
        state['multi'] = {state['sel']}
        a.dirty = True
        refresh_list()
        load_fields()
        redraw()

    def reset_screen():
        screen = state['screen']
        if messagebox.askyesno(_('Сброс'), _('Вернуть все элементы этого экрана к начальным (текст, положение, размер, видимость)?'), parent=win):
            if screen in ('title', 'pause'):
                cfg['screens'][screen] = stack(screen)
            else:
                cfg.setdefault('overrides', {})[screen] = {}
            state['sel'] = 0
            state['multi'] = {0}
            a.dirty = True
            refresh_list()
            load_fields()
            redraw()
    ttk.Button(actions, text=_('Показать / скрыть'), command=toggle_visible).pack(side='left', padx=2)
    ttk.Button(actions, text=_('Добавить текст'), command=add_label).pack(side='left', padx=2)
    ttk.Button(actions, text=_('Удалить текст'), command=delete_label).pack(side='left', padx=2)
    ttk.Button(actions, text=_('Сбросить экран'), command=reset_screen).pack(side='left', padx=2)

    def change_screen(*_ignored):
        state['screen'] = next((k for k, v in SCREENS.items() if v == screen_var.get()), 'title')
        state['sel'] = 0
        state['multi'] = {0}
        refresh_list()
        load_fields()
        redraw()
    combo.bind('<<ComboboxSelected>>', change_screen)

    def handle_hit(x, y):
        el = current()
        if el is None or el['kind'] != 'button':
            return False
        l, t, r, b = element_rect(el)
        return any(abs(x - hx) <= 8 and abs(y - hy) <= 8 for hx, hy in ((l, t), (r, t), (l, b), (r, b)))

    def press(event):
        canvas.focus_set()
        state['mode'] = None
        state['band'] = None
        if len(state['multi']) <= 1 and handle_hit(event.x, event.y):
            state['mode'] = ('resize',)
            return
        items = elements()
        shift = bool(event.state & 0x1)
        state['mode'] = ('band', event.x, event.y)
        for i in range(len(items) - 1, -1, -1):
            l, t, r, b = element_rect(items[i])
            if l - 3 <= event.x <= r + 3 and t - 3 <= event.y <= b + 3:
                book.select(tabs['button'])
                if shift:
                    now = set(state['multi']) | {state['sel']}
                    if i in now and len(now) > 1:
                        now.discard(i)
                    else:
                        now.add(i)
                    state['multi'] = now
                    select(i if i in now else min(now), keep=True)
                elif i in state['multi'] and len(state['multi']) > 1:
                    select(i, keep=True)
                else:
                    select(i)
                state['mode'] = ('move', event.x - (l + r) / 2, event.y - (t + b) / 2, event.x, event.y)
                return

    def drag(event):
        mode = state['mode']
        el = current()
        if not mode:
            return
        if mode[0] == 'band':
            state['band'] = (mode[1], mode[2], event.x, event.y)
            redraw()
            return
        if el is None:
            return
        ref = el['ref']
        if mode[0] == 'move':
            members = group()
            if len(members) > 1:
                dx = (event.x - mode[3]) / pw
                dy = (event.y - mode[4]) / ph
                state['mode'] = ('move', mode[1], mode[2], event.x, event.y)
                for member in members:
                    target = member['ref']
                    target['x'] = round(min(1.0, max(0.0, target['x'] + dx)), 4)
                    target['y'] = round(min(1.0, max(0.0, target['y'] + dy)), 4)
            else:
                x = (event.x - mode[1]) / pw
                y = (event.y - mode[2]) / ph
                if event.state & 0x4:
                    x = round(x * 20) / 20
                    y = round(y * 20) / 20
                ref['x'] = round(min(1.0, max(0.0, x)), 4)
                ref['y'] = round(min(1.0, max(0.0, y)), 4)
        elif mode[0] == 'resize' and el['kind'] == 'button':
            ref['w'] = round(min(2.0, max(0.03, 2 * abs(event.x - ref['x'] * pw) / pw)), 4)
            ref['h'] = round(min(2.0, max(0.03, 2 * abs(event.y - ref['y'] * ph) / ph)), 4)
        sync_fields()
        touch()

    def release(event):
        mode = state['mode']
        state['mode'] = None
        if mode and mode[0] == 'band':
            band = state.get('band')
            state['band'] = None
            if band:
                l0, r0 = sorted((band[0], band[2]))
                t0, b0 = sorted((band[1], band[3]))
                found = set()
                for i, member in enumerate(elements()):
                    l, t, r, b = element_rect(member)
                    if l <= r0 and r >= l0 and t <= b0 and b >= t0:
                        found.add(i)
                if found:
                    state['multi'] = found
                    state['sel'] = min(found)
                    refresh_list()
                    load_fields()
            redraw()

    def nudge(dx, dy, event):
        el = current()
        if el is None:
            return 'break'
        step = 0.01 if event.state & 1 else 0.002
        for member in group():
            ref = member['ref']
            ref['x'] = round(min(1.0, max(0.0, ref['x'] + dx * step)), 4)
            ref['y'] = round(min(1.0, max(0.0, ref['y'] + dy * step)), 4)
        sync_fields()
        touch()
        return 'break'
    canvas.bind('<Button-1>', press)
    canvas.bind('<B1-Motion>', drag)
    canvas.bind('<ButtonRelease-1>', release)
    for name_, dx_, dy_ in (('Left', -1, 0), ('Right', 1, 0), ('Up', 0, -1), ('Down', 0, 1)):
        canvas.bind('<' + name_ + '>', lambda e, dx_=dx_, dy_=dy_: nudge(dx_, dy_, e))

    ttk.Button(footer, text=_('Закрыть'), command=win.destroy).pack(side='right', padx=6)
    ttk.Label(footer, text=_('Перетаскивайте элементы мышью (Ctrl — по сетке 5%), углы кнопки меняют размер, стрелки двигают. Изменения применяются сразу. Не забудьте сохранить проект.')).pack(side='left')
    refresh_list()
    load_fields()
    redraw()
    wait(a, win)
