"""Собирает мини-гайд по движку: картинки, звуки и assets/guide_project.json.

Запуск: python tools/make_guide.py
Файлы перезаписываются. Свою графику можно подложить поверх, имена оставить прежними.
"""
import json
import math
import struct
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
T = 128
W, H = 12 * T, 8 * T
sys.path.insert(0, str(ROOT))

PROFILES = {
    'hero_blue': dict(name='Алекс — синий', kind='character', file='hero_blue.png', frame_size=[80, 112], counts=[8, 8, 8, 8], anchor=[40, 108]),
    'hero_red': dict(name='Мира — красный', kind='character', file='hero_red.png', frame_size=[80, 112], counts=[8, 8, 8, 8], anchor=[40, 108]),
    'npc_green': dict(name='Сосед — зелёный', kind='character', file='npc_green.png', frame_size=[80, 112], counts=[8, 8, 8, 8], anchor=[40, 108]),
    'npc_purple': dict(name='Мастер — фиолетовый', kind='character', file='npc_purple.png', frame_size=[80, 112], counts=[8, 8, 8, 8], anchor=[40, 108]),
    'lever_red': dict(name='Рычаг красный', kind='object', file='lever_red.png', frame_size=[96, 112], counts=[2], anchor=[48, 106]),
    'lever_brass': dict(name='Рычаг латунный', kind='object', file='lever_brass.png', frame_size=[96, 112], counts=[2], anchor=[48, 106]),
    'floor_button': dict(name='Напольная кнопка', kind='object', file='floor_button.png', frame_size=[96, 112], counts=[2], anchor=[48, 106]),
    'door_wood': dict(name='Дверь деревянная', kind='object', file='door_wood.png', frame_size=[128, 192], counts=[2], anchor=[64, 188]),
}

FILES = dict(
    hub='guide_hub.png', picture='guide_picture.png', faces='guide_faces.png',
    ding='guide_ding.wav', click='guide_click.wav',
    icon_key='guide_item_key.png', icon_note='guide_item_note.png', icon_badge='guide_item_badge.png', icon_candy='guide_item_candy.png',
    music_hub='guide_music_hub.wav', music_cinema='guide_music_cinema.wav',
    table='guide_table.png', mug='guide_mug.png', book='guide_book.png', lamp='guide_lamp.png', paper='guide_paper.png',
)


# ---------- описание событий ----------

def pg(name, profile='none', frame=0, commands=None, condition=None, trigger='action', direction=0, solid=None, movement=None):
    d = dict(name=name, profile=profile, frame=frame, direction=direction, trigger=trigger, condition=condition or {}, commands=commands or [])
    if solid is not None:
        d['solid'] = solid
    if movement:
        d['movement'] = movement
    return d


def ev(name, x, y, pages, w=None, h=None, ox=None, oy=None):
    d = dict(id=name, name=name, x=x, y=y, pages=pages)
    for key, value in (('w', w), ('h', h), ('ox', ox), ('oy', oy)):
        if value is not None:
            d[key] = value
    return d


def say(text, name='', face=None, **style):
    c = dict(type='text', name=name, text=text)
    if face:
        c['face'] = dict(id='guide', emotion=face)
    if style:
        c['style'] = style
    return c


def ask(text, options, name='', cancel=None, face=None, **style):
    c = dict(type='choice', name=name, text=text, options=[dict(label=a, commands=b) for a, b in options])
    if cancel is not None:
        c['cancel'] = cancel
    if face:
        c['face'] = dict(id='guide', emotion=face)
    if style:
        c['style'] = style
    return c


def when(condition, then, otherwise=None):
    return dict(type='if', condition=condition, then=then, **{'else': otherwise or []})


def sw(flag, op='on'):
    return dict(type='switch', flag=flag, operation=op)


def local(flag, op='on'):
    return dict(type='self_switch', flag=flag, operation=op)


def var(key, op, value):
    return dict(type='variable', var=key, operation=op, value=value)


def wait(seconds):
    return dict(type='wait', seconds=seconds)


def sound(key, volume=100):
    return dict(type='sound', file=FILES[key], volume=volume)


def go(target, tx, ty, direction=0):
    return dict(type='transfer', target=target, tx=tx, ty=ty, direction=direction)


def note(text):
    return dict(type='comment', text=text)


def c_sw(flag, value=True):
    return {'switch': flag, 'value': value}


def c_local(flag='A'):
    return {'self': flag, 'self_value': True}


def c_item(key, op, value):
    return {'item': key, 'item_op': op, 'item_value': value}


def give(key, count=1):
    return dict(type='give_item', item=key, count=count)


def take(key, count=1):
    return dict(type='take_item', item=key, count=count)


def c_var(key, op, value):
    return {'var': key, 'op': op, 'var_value': value}


def route(*ops):
    return [dict(op=o) if isinstance(o, str) else o for o in ops]


class Room:
    def __init__(self, key, title, sub, floor, spawn=(5, 5), music=None):
        self.key, self.title, self.sub, self.floor = key, title, sub, floor
        self.spawn, self.music = spawn, music
        self.events, self.captions, self.blocked, self.edges, self.decor = [], [], [], [], []
        self.image = 'guide_room_%s.png' % key

    def add(self, event, caption=None, dy=0):
        self.events.append(event)
        if caption:
            self.captions.append((event['x'], event['y'], caption, dy))
        return event

    def exit(self, target, tx, ty):
        self.add(ev('Выход', 5, 7, [pg('Выход', trigger='touch', commands=[go(target, tx, ty, 0)])], w=2, h=1))

    def data(self, mid):
        m = dict(width=12, height=8, tile_size=T, image=self.image, image_size=[W, H],
                 spawn=[(self.spawn[0] + 0.5) * T, (self.spawn[1] + 0.85) * T],
                 blocked=[list(b) for b in self.blocked], events=self.events, edges=[list(e) for e in self.edges], objects=[])
        if self.music:
            m['music'] = FILES[self.music]
        return m


def layer(name, key, x, y, commands, scale=1.0, highlight='outline', once=False, condition=None):
    return dict(name=name, file=FILES[key], x=x, y=y, scale=scale, highlight=highlight, once=once, condition=condition or {}, commands=commands)



# ---------- содержание ----------

HUB_ROOMS = [
    ('Диалоги', 'Диалоги'), ('Переключатели', 'Рычаги'), ('Переменные', 'Числа, вещи'),
    ('Движение', 'Движение'), ('Области', 'Области'), ('Кино', 'Кино'),
]
DOOR_X = [1, 3, 5, 7, 9, 11]

hub = Room('hub', 'Холл', '', '#33415c', spawn=(6, 6), music='music_hub')
hub.blocked = [(x, y) for x in range(12) for y in range(3)]
hub.add(ev('Гид', 5, 5, [
    pg('Знакомство', 'npc_purple', 0, [
        note('Первая страница: срабатывает один раз, потом включается локальный переключатель A.'),
        say('Привет! Я Гид. Это мини-путеводитель по RPG Constructor: каждая дверь наверху ведёт в комнату с примерами одной возможности.', 'Гид', 'happy'),
        say('Ходи стрелками или WASD. Пробел или Enter — поговорить и нажать. Esc открывает меню паузы, F11 — полный экран, колёсико мыши — приближение.', 'Гид', 'calm'),
        say('Любой пример можно открыть в редакторе: двойной щелчок по событию покажет команды, из которых оно собрано.', 'Гид', 'calm'),
        local('A'),
    ], solid=True),
    pg('Справка', 'npc_purple', 0, [
        ask('О чём рассказать?', [
            ('Управление', [say('Стрелки или WASD — ходить. Пробел или Enter — говорить и нажимать. Esc — меню паузы. F11 или Alt+Enter — полный экран. F3 — счётчик кадров. Колёсико, + и − — приближение, 0 — сбросить.', 'Гид', 'calm')]),
            ('Как устроен проект', [
                say('Проект — это набор карт. На карте стоят события: люди, рычаги, двери, невидимые области.', 'Гид', 'calm'),
                say('У события есть страницы — состояния. Показывается последняя страница, у которой выполнено условие. А страница состоит из команд: текст, выбор, переключатели, переходы и так далее.', 'Гид', 'calm'),
            ]),
            ('Предметы', [
                say('Предметы можно давать и забирать командами, а условием проверять, есть ли они у героя. Открыть инвентарь — Esc, затем «Предметы».', 'Гид', 'calm'),
                say('Загляни в комнату «Числа, вещи»: там сундук, запертая дверь и продавец.', 'Гид', 'happy'),
            ]),
            ('Что делать дальше', [
                say('Создай свой проект, подложи картинку карты, расставь события и свяжи их переключателями.', 'Гид', 'happy'),
                say('Готовую игру можно собрать в отдельную папку: Файл → Экспортировать игру…', 'Гид', 'calm'),
            ]),
            ('Ничего, спасибо', [say('Тогда осматривайся. Двери наверху ведут в комнаты.', 'Гид', 'happy')]),
        ], 'Гид', cancel=[say('Хорошо, загляни, если что-то понадобится.', 'Гид', 'calm')], face='calm'),
    ], condition=c_local('A'), solid=True),
]))
for (rid, short), x in zip(HUB_ROOMS, DOOR_X):
    hub.add(ev('Дверь ' + rid, x, 2, [pg('Дверь', 'door_wood', 0, [go(rid, 5, 6, 3)])]))

# --- 1. Диалоги
r1 = Room('dialogs', 'Диалоги', 'текст, стили, портреты и выбор', '#2f5d62', spawn=(5, 6))
r1.exit('Холл', 1, 3)
r1.add(ev('Скорость', 2, 3, [pg('Скорость', 'npc_green', 0, [
    note('Скорость печати — в стиле реплики. 0 — сразу.'),
    say('Эта реплика печатается по буквам: скорость 30 символов в секунду.', 'Печатающий', speed=30),
    say('А эта быстрее — 90 символов в секунду.', 'Печатающий', speed=90),
    say('Без настройки скорости текст появляется сразу целиком.', 'Печатающий'),
], solid=True)]), 'скорость текста', 0)
r1.add(ev('Положение', 5, 2, [pg('Положение', 'hero_red', 0, [
    say('Окно диалога может быть сверху…', 'Мира', position='top', name_color='#7fd1ff'),
    say('…посередине…', 'Мира', position='center', text_color='#ffd35e'),
    say('…или снизу. Цвет текста и имени задаётся для каждой реплики отдельно.', 'Мира', position='bottom', text_color='#a8f0b5', name_color='#ff9aa8'),
], solid=True)]), 'положение и цвета', 0)
r1.add(ev('Портреты', 9, 3, [pg('Портреты', 'npc_purple', 0, [
    say('У реплики может быть портрет с эмоцией. Вот спокойное лицо.', 'Мастер', 'calm'),
    say('А вот радостное.', 'Мастер', 'happy'),
    say('Портрет можно поставить справа. Удивлённое лицо!', 'Мастер', 'surprised', face_side='right'),
], solid=True)]), 'портреты', 0)
r1.add(ev('Автомат ответов', 3, 5, [pg('Выбор', 'lever_brass', 0, [
    ask('Нажми кнопку.', [
        ('Красная', [say('Красная кнопка загорелась.', 'Автомат')]),
        ('Зелёная', [
            say('Зелёная кнопка спрашивает ещё раз.', 'Автомат'),
            ask('Точно зелёная?', [
                ('Да', [say('Принято: зелёная.', 'Автомат')]),
                ('Нет', [say('Тогда выбирай заново.', 'Автомат')]),
            ], 'Автомат'),
        ]),
        ('Не нажимать', [say('Кнопки остались как были.', 'Автомат')]),
    ], 'Автомат', cancel=[say('Окно выбора закрыто клавишей Escape.', 'Автомат')]),
])]), 'выбор ответов', 0)
r1.add(ev('Многострочный текст', 8, 5, [pg('Текст', 'floor_button', 0, [
    say('В реплике можно сделать\nперенос строки вручную.\nА длинный текст движок сам делит на страницы по словам, поэтому писать можно сколько угодно: следующая страница открывается по нажатию Пробела или Enter.', 'Табличка'),
])]), 'переносы строк', 0)

# --- 2. Переключатели
r2 = Room('switches', 'Переключатели', 'общие и локальные переключатели, страницы', '#5a4a7a', spawn=(5, 6))
r2.exit('Холл', 3, 3)
r2.blocked = [(8, y) for y in range(8) if y != 3]
r2.add(ev('Рычаг', 2, 3, [
    pg('Выключен', 'lever_red', 0, [sound('click'), sw('door_open', 'on'), say('Щёлк! Общий переключатель «Дверь открыта» включён.')]),
    pg('Включён', 'lever_red', 1, [sound('click'), sw('door_open', 'off'), say('Щёлк! Переключатель выключен, дверь закрылась.')], condition=c_sw('door_open')),
]), 'общий переключатель', 0)
r2.add(ev('Дверь', 8, 3, [
    pg('Закрыта', 'door_wood', 0, [say('Заперто. Включи рычаг слева.')], solid=True),
    pg('Открыта', 'door_wood', 1, [], condition=c_sw('door_open'), solid=False),
]), 'страницы: закрыта / открыта', 0)
r2.add(ev('Награда', 10, 4, [pg('Награда', 'hero_red', 0, [
    say('Ты прошёл за дверь. Она открывается по общему переключателю, который включает рычаг: он виден всем событиям проекта.', 'Мира'),
], solid=True)]))
r2.add(ev('Кнопка', 2, 5, [
    pg('Отпущена', 'floor_button', 0, [say('Нажато. Это локальный переключатель A: он принадлежит только этой кнопке.'), local('A')]),
    pg('Нажата', 'floor_button', 1, [say('Кнопка уже нажата. Другие события этого не знают.'), local('A', 'off')], condition=c_local('A')),
]), 'локальный переключатель', 0)
r2.add(ev('Сосед', 5, 4, [
    pg('Первый разговор', 'npc_green', 0, [say('Привет! У меня три страницы. Сейчас показана первая.', 'Сосед'), local('A')], solid=True),
    pg('Знакомы', 'npc_green', 0, [say('Мы уже знакомы — включился локальный переключатель, и показана вторая страница.', 'Сосед')], condition=c_local('A'), solid=True),
    pg('Дверь открыта', 'npc_green', 0, [say('Дверь открыта! Третья страница стоит последней и побеждает, когда включён общий переключатель.', 'Сосед')], condition=c_sw('door_open'), solid=True),
]), 'три страницы', 0)

# --- 3. Переменные и предметы
r3 = Room('variables', 'Переменные', 'числа, условия и предметы', '#6b5b2e', spawn=(5, 6))
r3.exit('Холл', 5, 3)
r3.blocked = [(8, y) for y in range(8) if y != 3]
r3.add(ev('Копилка', 2, 3, [pg('Копилка', 'lever_brass', 0, [
    var('var_001', 'add', 1),
    say('Монета упала в копилку. Монет: {var_001}.'),
])]), 'монета +1', 0)
r3.add(ev('Сброс', 2, 5, [pg('Сброс', 'lever_red', 0, [
    var('var_001', 'set', 0),
    say('Копилка пуста. Монет: {var_001}.'),
])]), 'обнулить', 0)
r3.add(ev('Продавец', 6, 3, [pg('Продавец', 'npc_green', 0, [
    when(c_var('var_001', '>=', 3),
         [var('var_001', 'sub', 3), give('item_003'), say('Держи значок! Он стоил 3 монеты. Осталось: {var_001}. Значков у тебя: {item_003}.', 'Продавец')],
         [say('Значок стоит 3 монеты, а у тебя {var_001}.', 'Продавец')]),
], solid=True)]), 'условие «если»', 0)
r3.add(ev('Охранник', 6, 5, [
    pg('Мало', 'hero_red', 0, [say('Монет мало: {var_001}. Приходи с тремя.', 'Охранник')], solid=True),
    pg('Хватает', 'hero_red', 0, [say('Уже {var_001} монет — можно к продавцу.', 'Охранник')], condition=c_var('var_001', '>=', 3), solid=True),
    pg('Много', 'hero_red', 0, [say('{var_001} монет! Страница выбирается по значению переменной.', 'Охранник')], condition=c_var('var_001', '>=', 6), solid=True),
]), 'страница по числу', 0)
r3.add(ev('Сундук', 4, 4, [
    pg('Закрыт', 'floor_button', 0, [give('item_001'), give('item_004', 3), say('В сундуке ржавый ключ и три конфеты. Открой инвентарь: Esc → Предметы.'), local('A')]),
    pg('Пуст', 'floor_button', 1, [say('Сундук пуст.')], condition=c_local('A')),
]), 'дать предмет', 0)
r3.add(ev('Замок', 8, 3, [
    pg('Заперто', 'door_wood', 0, [when(c_item('item_001', '>=', 1), [say('Ключ подошёл, замок открыт. Ключ остался в замке: он исчезает из инвентаря.'), take('item_001'), local('A')], [say('Заперто. Нужен ржавый ключ — поищи в сундуке.')])], solid=True),
    pg('Открыто', 'door_wood', 1, [], condition=c_local('A'), solid=False),
]), 'условие «есть предмет»', 0)
r3.add(ev('Хранитель', 10, 4, [
    pg('Первый раз', 'npc_purple', 0, [say('Ты открыл дверь ключом. Держи записку: её можно перечитывать из инвентаря.', 'Хранитель'), give('item_002'), local('A')], solid=True),
    pg('Потом', 'npc_purple', 0, [say('Записка уже у тебя. Предметы сохраняются вместе с игрой.', 'Хранитель')], condition=c_local('A'), solid=True),
]), 'выдать предмет', 0)

# --- 4. Движение
r4 = Room('movement', 'Движение', 'как ходят NPC, стены и уступ', '#3f6e45', spawn=(5, 6))
r4.exit('Холл', 7, 3)
r4.blocked = [(1, 6), (2, 6)]
r4.edges = [(x, 4, 3) for x in range(9)]
r4.add(ev('Часовой', 1, 2, [pg('Стоит', 'npc_purple', 0, [say('Я стою на месте: режим «не двигается». Но я твёрдый — меня не обойти насквозь.', 'Часовой')], solid=True)]), 'стоит', 0)
r4.add(ev('Маятник', 3, 2, [pg('Маршрут', 'npc_green', 0, [say('Я хожу по маршруту: вправо, пауза, влево, пауза — и по кругу.', 'Маятник')], solid=True,
    movement=dict(mode='route', speed=90, delay=0.5, repeat=True, route=route('right', dict(op='wait', seconds=1), 'left', dict(op='wait', seconds=1))))]), 'по маршруту', 0)
r4.add(ev('Бродяга', 6, 2, [pg('Случайно', 'hero_red', 0, [say('Я бреду куда придётся, но не дальше одной клетки от дома.', 'Бродяга')], solid=True,
    movement=dict(mode='random', speed=70, delay=1.0, radius=1))]), 'случайно', 0)
r4.add(ev('Поворотник', 9, 2, [pg('Поворот', 'npc_purple', 0, [say('Я не хожу, а только поворачиваюсь: вниз, влево, вверх, вправо.', 'Поворотник')], solid=True,
    movement=dict(mode='route', speed=90, delay=0.3, repeat=True, route=route(dict(op='turn', direction=0), dict(op='wait', seconds=1), dict(op='turn', direction=1), dict(op='wait', seconds=1), dict(op='turn', direction=3), dict(op='wait', seconds=1), dict(op='turn', direction=2), dict(op='wait', seconds=1))))]), 'поворачивается', 0)
r4.add(ev('Тень', 10, 6, [pg('Тень', 'npc_green', 0, [say('Я иду за тобой — режим «приближается». Мешать тебе я не буду, я не твёрдая.', 'Тень')], solid=False,
    movement=dict(mode='approach', speed=60, delay=0.4))]), 'идёт за героем', 0)
r4.add(ev('Табличка', 8, 5, [pg('Табличка', 'lever_brass', 0, [
    say('Тёмная клетка — непроходимая. Её отмечают в редакторе, никаких событий не нужно.'),
    say('Линия над рядом — одностороннее ребро: вниз спрыгнуть можно, вверх подняться нельзя. Вернуться наверх можно только через проход справа.'),
])]), 'прочитай', 0)

# --- 5. Области
r5 = Room('areas', 'Области', 'события больше одной клетки', '#6d3f48', spawn=(5, 6))
r5.exit('Холл', 9, 3)
r5.add(ev('Ковёр', 4, 1, [
    pg('Первый вход', trigger='touch', commands=[say('Область сработала сама, как только герой на неё ступил. Это запуск «касанием».'), local('A')]),
    pg('Тихо', trigger='touch', commands=[], condition=c_local('A')),
], w=4, h=2))
r5.add(ev('Полка', 2, 4, [pg('Полка', commands=[say('Это событие шириной в три клетки. Нажать на него можно с любой из них.')])], w=3, h=1, ox=1))
r5.add(ev('Пруд', 8, 4, [pg('Пруд', commands=[say('Пруд занимает 3×3 клетки. У страницы включена «непроходимость», поэтому герой его обходит.')], solid=True)], w=3, h=3))
r5.add(ev('Подсказка', 1, 2, [pg('Подсказка', 'hero_red', 0, [
    say('Цветные рамки на полу показывают области. У события можно задать ширину и высоту, и тогда оно занимает прямоугольник из клеток.', 'Мира'),
], solid=True)]), 'прочитай', 0)

# --- 6. Кино
r6 = Room('cinema', 'Кино', 'затемнение, звук, картинки, сохранение', '#2d2d3d', spawn=(5, 6), music='music_cinema')
r6.exit('Холл', 11, 3)
r6.add(ev('Режиссёр', 2, 3, [pg('Свет', 'hero_red', 0, [
    say('Сейчас свет погаснет.', 'Режиссёр'),
    dict(type='fade_out', seconds=1.0), wait(1.0),
    say('…и снова загорится.', 'Режиссёр'),
    dict(type='fade_in', seconds=1.0),
], solid=True)]), 'затемнение', 0)
r6.add(ev('Невидимка', 5, 3, [pg('Исчезновение', 'lever_red', 0, [
    dict(type='hide_hero', seconds=1.0), wait(0.5),
    say('Героя здесь нет. Он плавно растворился.'),
    dict(type='show_hero', seconds=1.0),
])]), 'герой исчезает', 0)
r6.add(ev('Кинозал', 8, 3, [pg('Картинка', 'lever_brass', 0, [
    dict(type='parallel', commands=[dict(type='show_image', file=FILES['picture'], transition='fade', duration=0.5), sound('ding')]),
    wait(0.6),
    say('Картинка и звук появились одновременно. Блок «параллельно» запускает несколько команд сразу.'),
    dict(type='and'),
    dict(type='hide_image'),
])]), 'картинка + звук', 0)
r6.add(ev('Журнал', 5, 5, [pg('Сохранение', 'floor_button', 0, [
    say('Сохраню игру в первый слот.'),
    dict(type='save_game', mode='window', slot=1),
])]), 'сохранение', 0)
r6.add(ev('Стол', 2, 5, [pg('Стол', 'lever_brass', 0, [
    say('Подойди к предметам на столе: наведи мышь и нажми. Esc закрывает картинку.'),
    dict(type='interactive', background=FILES['table'], auto_close=False, layers=[
        layer('Лампа', 'lamp', 960, 110, [say('Лампа светит тёплым светом. Слои можно менять местами и накладывать друг на друга.')]),
        layer('Кружка', 'mug', 330, 300, [say('Кружка ещё тёплая. Под ней лежала конфета.'), give('item_004')], highlight='both', once=True),
        layer('Книга', 'book', 560, 360, [say('Ты пролистал книгу, и оттуда выпала записка. Она появилась на столе: слой показывается по условию.'), local('A')], highlight='bright'),
        layer('Записка', 'paper', 880, 470, [say('Записка с короткой надписью. Теперь она у тебя в инвентаре.'), give('item_002')], once=True, condition=c_local('A')),
    ]),
    say('Картинка закрыта, и событие продолжается.'),
])]), 'интерактивная картинка', 0)

r6.add(ev('Видео', 9, 5, [pg('Видео', 'npc_green', 0, [
    say('Команда «Показать видео» запускает ролик на весь экран. В этом примере ролика нет: выбери свой файл прямо в команде.', 'Киномеханик'),
], solid=True)]), 'видео', 0)

ROOMS = {'Холл': hub}
for (rid, short), room in zip(HUB_ROOMS, (r1, r2, r3, r4, r5, r6)):
    ROOMS[rid] = room
ORDER = ['Холл'] + [rid for rid, _ in HUB_ROOMS]


ITEMS = {
    'item_001': dict(name='Ржавый ключ', description='Открывает запертую дверь в комнате «Переменные».', icon=FILES['icon_key'], kind='key', stack=1, consume=False,
                     on_use=[say('Ключ подходит к запертой двери в комнате «Переменные».')]),
    'item_002': dict(name='Записка', description='Короткая записка. Её можно читать сколько угодно.', icon=FILES['icon_note'], kind='item', stack=9, consume=False,
                     on_use=[say('«Предметы лежат в инвентаре: Esc, затем «Предметы». Их можно давать, забирать и проверять условиями.»', 'Записка')]),
    'item_003': dict(name='Значок', description='Память о покупке у продавца. Использовать его нельзя.', icon=FILES['icon_badge'], kind='item', stack=9, consume=False, on_use=[]),
    'item_004': dict(name='Конфета', description='Сладкая. Расходуется при использовании и добавляет монету.', icon=FILES['icon_candy'], kind='item', stack=9, consume=True,
                     on_use=[var('var_001', 'add', 1), say('Сладко! Монета в копилку: теперь {var_001}.')]),
}


def project():
    faces = {'guide': dict(name='Гид', emotions=[
        dict(id='calm', name='Спокойно', file=FILES['faces'], cols=3, rows=1, index=0),
        dict(id='happy', name='Радость', file=FILES['faces'], cols=3, rows=1, index=1),
        dict(id='surprised', name='Удивление', file=FILES['faces'], cols=3, rows=1, index=2)])}
    p = dict(
        format_version=8, title='Мини-гайд по RPG Constructor', start_map='Холл',
        maps={mid: ROOMS[mid].data(mid) for mid in ORDER},
        profiles=PROFILES, hero='hero_blue',
        switches={'door_open': 'Дверь открыта'}, variables={'var_001': 'Монеты'}, items=ITEMS,
        faces=faces, speed=240, animation_fps=10, camera_zoom=0.8, font='', font_size=22,
        preview='native', output_size=[1920, 1080], object_defs={},
    )
    try:
        from project import menu_config
        menu = menu_config.default_menu()
        menu['enabled'] = True
        menu['title']['text'] = 'Мини-гайд'
        menu['pause_title'] = 'Пауза'
        p['menu'] = menu
        menu_config.ensure(p)
    except Exception as exc:
        print('Меню не добавлено:', exc)
    return p


# ---------- графика ----------

def make_images():
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        return ImageFont.truetype(str(ASSETS / 'DejaVuSans.ttf'), size)

    def fit(draw, text, width, size, low=11):
        while size > low and draw.textlength(text, font=font(size)) > width:
            size -= 1
        return font(size)

    def base(floor):
        img = Image.new('RGB', (W, H), floor)
        d = ImageDraw.Draw(img, 'RGBA')
        for i in range(0, W + 1, T):
            d.line([(i, 0), (i, H)], fill=(255, 255, 255, 26), width=1)
        for j in range(0, H + 1, T):
            d.line([(0, j), (W, j)], fill=(255, 255, 255, 26), width=1)
        d.rectangle([0, 0, W - 1, H - 1], outline=(255, 255, 255, 90), width=6)
        return img, d

    def label(d, xy, text, size, fill=(255, 255, 255, 235), anchor='la'):
        d.text(xy, text, font=font(size), fill=fill, anchor=anchor)

    def tag(d, tx_, ty_, tw, th, text, color, size=22):
        r = (tx_ * T + 4, ty_ * T + 4, (tx_ + tw) * T - 4, (ty_ + th) * T - 4)
        d.rectangle(r, fill=color + (70,), outline=color + (230,), width=3)
        d.text(((r[0] + r[2]) / 2, r[1] + 8), text, font=fit(d, text, r[2] - r[0] - 12, size), fill=(255, 255, 255, 240), anchor='ma')

    # холл
    img, d = base('#3a4a68')
    d.rectangle([0, 0, W, 3 * T], fill='#1d2536')
    d.rectangle([0, 3 * T - 14, W, 3 * T], fill='#0f1522')
    for n, ((rid, short), x) in enumerate(zip(HUB_ROOMS, DOOR_X), 1):
        cx = (x + 0.5) * T
        d.rounded_rectangle([cx - 58, 26, cx + 58, 122], radius=10, fill='#2c3854', outline='#9fb4d9', width=3)
        label(d, (cx, 34), str(n), 40, anchor='ma')
        d.text((cx, 94), short, font=fit(d, short, 104, 22), fill=(235, 240, 255, 255), anchor='ma')
    label(d, (W / 2, 3 * T + 22), 'Подойди к двери и нажми Пробел или Enter', 26, (255, 255, 255, 200), 'ma')
    label(d, (W / 2, H - 40), 'Мини-гайд по RPG Constructor', 28, (255, 255, 255, 140), 'ma')
    img.save(ASSETS / FILES['hub'])

    def room_image(room, extra=None):
        img, d = base(room.floor)
        label(d, (24, 14), '%s · %s' % (list(ROOMS).index(room.title) if room.title in ROOMS else '', room.title.upper()), 34)
        label(d, (24, 56), room.sub, 20, (255, 255, 255, 190))
        for bx, by in room.blocked:
            d.rectangle([bx * T, by * T, (bx + 1) * T, (by + 1) * T], fill=(10, 10, 14, 200))
            d.line([(bx * T, by * T), ((bx + 1) * T, (by + 1) * T)], fill=(255, 255, 255, 40), width=2)
        if extra:
            extra(d)
        for x, y, text, dy in room.captions:
            d.text(((x + 0.5) * T, (y + 1) * T + 6 + dy), text, font=fit(d, text, 2 * T - 10, 19), fill=(255, 255, 255, 215), anchor='ma')
        if any(e['id'] == 'Выход' for e in room.events):
            tag(d, 5, 7, 2, 1, 'ВЫХОД ▼', (110, 220, 140), 26)
        return img

    names = {rid: n for n, (rid, _) in enumerate(HUB_ROOMS, 1)}
    for rid, room in ROOMS.items():
        if rid == 'Холл':
            continue
        room.title_num = names[rid]

    def number_title(room):
        return '%d · %s' % (names[next(k for k, v in ROOMS.items() if v is room)], room.title.upper())

    def wall(d):
        d.rectangle([8 * T, 0, 9 * T, H], fill='#14141c')
        d.rectangle([8 * T, 3 * T, 9 * T, 4 * T], fill=(0, 0, 0, 0))
        d.text((10 * T, 80), 'за дверью', font=font(22), fill=(255, 255, 255, 170), anchor='ma')

    def ledge(d):
        d.rectangle([0, 4 * T - 4, 9 * T, 4 * T + 18], fill=(0, 0, 0, 140))
        d.line([(0, 4 * T), (9 * T, 4 * T)], fill=(255, 220, 120, 255), width=4)
        for i in range(9):
            d.text(((i + 0.5) * T, 4 * T + 22), '▼', font=font(20), fill=(255, 220, 120, 220), anchor='ma')
        d.text((24, 4 * T - 40), 'уступ: вниз можно, вверх нельзя', font=font(20), fill=(255, 235, 170, 235))
        d.text((10.5 * T, 4 * T + 22), '▲ проход наверх', font=font(20), fill=(200, 255, 210, 230), anchor='ma')
        d.text((1.5 * T + 10, 6 * T + 56), 'непроходимо', font=font(18), fill=(255, 255, 255, 150), anchor='ma')

    def areas(d):
        tag(d, 4, 1, 4, 2, 'КОВЁР · касание', (230, 100, 100))
        tag(d, 1, 4, 3, 1, 'ПОЛКА · 3×1', (100, 150, 240))
        tag(d, 8, 4, 3, 3, 'ПРУД · 3×3 · непроходимо', (70, 150, 230))

    extras = {'Переключатели': wall, 'Движение': ledge, 'Области': areas}
    for rid, room in ROOMS.items():
        if rid == 'Холл':
            continue
        room.title = number_title(room).split(' · ', 1)[1].title() if False else room.title
        img = room_image(room, extras.get(rid))
        d = ImageDraw.Draw(img)
        d.rectangle([14, 8, 520, 92], fill=room.floor)
        d.text((24, 14), number_title(room), font=font(34), fill=(255, 255, 255, 240))
        d.text((24, 56), room.sub, font=font(20), fill=(255, 255, 255, 190))
        img.save(ASSETS / room.image)

    def icon(name, draw_shape):
        pic = Image.new('RGBA', (128, 128), (0, 0, 0, 0))
        d2 = ImageDraw.Draw(pic)
        draw_shape(d2)
        pic.save(ASSETS / name)

    def key_shape(d2):
        d2.ellipse([20, 28, 70, 78], outline=(235, 190, 70, 255), width=10)
        d2.rectangle([66, 48, 112, 58], fill=(235, 190, 70, 255))
        d2.rectangle([96, 58, 104, 78], fill=(235, 190, 70, 255))
        d2.rectangle([82, 58, 90, 70], fill=(235, 190, 70, 255))

    def note_shape(d2):
        d2.rounded_rectangle([26, 14, 102, 114], radius=8, fill=(244, 236, 210, 255), outline=(150, 120, 80, 255), width=4)
        for y in range(34, 100, 14):
            d2.line([(40, y), (88, y)], fill=(130, 110, 90, 255), width=3)

    def badge_shape(d2):
        points = []
        for i in range(10):
            angle = math.pi / 5 * i - math.pi / 2
            radius = 52 if i % 2 == 0 else 24
            points.append((64 + radius * math.cos(angle), 66 + radius * math.sin(angle)))
        d2.polygon(points, fill=(120, 200, 255, 255), outline=(40, 90, 150, 255))

    def candy_shape(d2):
        d2.polygon([(14, 44), (38, 64), (14, 84)], fill=(240, 90, 130, 255))
        d2.polygon([(114, 44), (90, 64), (114, 84)], fill=(240, 90, 130, 255))
        d2.ellipse([32, 36, 96, 92], fill=(250, 130, 160, 255), outline=(170, 40, 80, 255), width=4)
        d2.line([(46, 48), (82, 80)], fill=(255, 255, 255, 220), width=6)

    icon(FILES['icon_key'], key_shape)
    icon(FILES['icon_note'], note_shape)
    icon(FILES['icon_badge'], badge_shape)
    icon(FILES['icon_candy'], candy_shape)

    # картинка для команды «Показать картинку»
    pic = Image.new('RGB', (1280, 720), '#1c2640')
    d = ImageDraw.Draw(pic, 'RGBA')
    for i in range(720):
        d.line([(0, i), (1280, i)], fill=(40 + i // 8, 60 + i // 10, 110 + i // 7))
    d.ellipse([880, 90, 1040, 250], fill=(255, 225, 130, 255))
    d.polygon([(0, 720), (0, 520), (300, 380), (560, 560), (820, 400), (1280, 600), (1280, 720)], fill=(30, 60, 70, 255))
    d.text((640, 90), 'Это картинка из команды', font=font(44), fill=(255, 255, 255, 240), anchor='ma')
    d.text((640, 150), '«Показать картинку»', font=font(52), fill=(255, 230, 150, 255), anchor='ma')
    pic.save(ASSETS / FILES['picture'])

    # интерактивная картинка: стол и предметы на отдельных прозрачных слоях
    table = Image.new('RGB', (1280, 720), '#2a3350')
    d = ImageDraw.Draw(table, 'RGBA')
    for i in range(430):
        d.line([(0, i), (1280, i)], fill=(36 + i // 12, 44 + i // 14, 78 + i // 9))
    d.rectangle([0, 430, 1280, 720], fill=(107, 74, 47, 255))
    for j in range(450, 720, 36):
        d.line([(0, j), (1280, j)], fill=(80, 54, 34, 255), width=3)
    d.rectangle([0, 424, 1280, 436], fill=(78, 52, 33, 255))
    d.text((640, 40), 'Наведи мышь на предмет и нажми', font=font(40), fill=(255, 255, 255, 230), anchor='ma')
    table.save(ASSETS / FILES['table'])

    mug = Image.new('RGBA', (160, 190), (0, 0, 0, 0))
    d = ImageDraw.Draw(mug)
    d.arc([96, 70, 152, 140], 270, 90, fill=(210, 210, 225, 255), width=12)
    d.rounded_rectangle([14, 36, 124, 178], radius=18, fill=(228, 228, 240, 255), outline=(120, 120, 150, 255), width=4)
    d.ellipse([14, 26, 124, 58], fill=(92, 56, 36, 255), outline=(120, 120, 150, 255), width=4)
    mug.save(ASSETS / FILES['mug'])

    book = Image.new('RGBA', (320, 180), (0, 0, 0, 0))
    d = ImageDraw.Draw(book)
    d.rounded_rectangle([8, 20, 312, 170], radius=10, fill=(236, 226, 196, 255), outline=(90, 60, 40, 255), width=4)
    d.rounded_rectangle([8, 10, 312, 150], radius=10, fill=(122, 38, 52, 255), outline=(70, 20, 30, 255), width=4)
    d.rectangle([40, 50, 280, 64], fill=(230, 190, 90, 255))
    d.rectangle([80, 80, 240, 90], fill=(230, 190, 90, 255))
    book.save(ASSETS / FILES['book'])

    lamp = Image.new('RGBA', (200, 320), (0, 0, 0, 0))
    d = ImageDraw.Draw(lamp)
    d.ellipse([40, 286, 160, 316], fill=(60, 60, 70, 255))
    d.rectangle([94, 120, 106, 296], fill=(70, 70, 82, 255))
    d.polygon([(30, 130), (170, 130), (140, 20), (60, 20)], fill=(240, 200, 90, 255), outline=(150, 110, 30, 255))
    lamp.save(ASSETS / FILES['lamp'])

    paper = Image.new('RGBA', (180, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(paper)
    d.polygon([(10, 20), (170, 6), (176, 104), (16, 114)], fill=(246, 240, 216, 255), outline=(150, 130, 90, 255))
    for y in (40, 60, 80):
        d.line([(34, y), (150, y - 3)], fill=(130, 110, 90, 255), width=3)
    paper.save(ASSETS / FILES['paper'])


    # портреты: три эмоции в одном файле
    sheet = Image.new('RGBA', (768, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(sheet)
    for i, mood in enumerate(('calm', 'happy', 'surprised')):
        ox = i * 256
        d.ellipse([ox + 28, 22, ox + 228, 230], fill=(255, 214, 170, 255), outline=(120, 80, 50, 255), width=5)
        d.pieslice([ox + 20, 6, ox + 236, 150], 180, 360, fill=(70, 50, 90, 255))
        if mood == 'happy':
            d.arc([ox + 70, 112, ox + 112, 140], 200, 340, fill=(40, 30, 30, 255), width=6)
            d.arc([ox + 144, 112, ox + 186, 140], 200, 340, fill=(40, 30, 30, 255), width=6)
            d.chord([ox + 84, 150, ox + 172, 214], 0, 180, fill=(150, 50, 60, 255), outline=(40, 30, 30, 255), width=4)
        else:
            r = 17 if mood == 'surprised' else 11
            for cx in (ox + 90, ox + 166):
                d.ellipse([cx - r, 128 - r, cx + r, 128 + r], fill=(255, 255, 255, 255), outline=(40, 30, 30, 255), width=3)
                d.ellipse([cx - 6, 128 - 6, cx + 6, 128 + 6], fill=(40, 30, 30, 255))
            if mood == 'surprised':
                d.ellipse([ox + 108, 170, ox + 148, 214], fill=(150, 50, 60, 255), outline=(40, 30, 30, 255), width=4)
            else:
                d.arc([ox + 92, 160, ox + 164, 200], 20, 160, fill=(40, 30, 30, 255), width=5)
    sheet.save(ASSETS / FILES['faces'])


# ---------- звук ----------

def write_wav(name, samples, rate=22050):
    import numpy as np
    data = np.clip(np.asarray(samples), -1, 1)
    pcm = (data * 32000).astype('<i2')
    with wave.open(str(ASSETS / name), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm.tobytes())


def make_sounds():
    import numpy as np
    rate = 22050

    def tone(freq, length, vol=0.5, decay=4.0):
        t = np.arange(int(rate * length)) / rate
        env = np.exp(-decay * t) * np.minimum(1, t * 200)
        return vol * env * (np.sin(2 * math.pi * freq * t) + 0.4 * np.sin(4 * math.pi * freq * t))

    write_wav(FILES['ding'], np.concatenate([tone(880, 0.12, 0.5, 6), tone(1320, 0.5, 0.5, 5)]))
    write_wav(FILES['click'], tone(300, 0.09, 0.6, 40))

    def loop(notes, beat, bars_len, vol=0.22, decay=2.2):
        total = int(rate * bars_len)
        out = np.zeros(total)
        for start, freq in notes:
            s = int(rate * start * beat)
            n = min(int(rate * beat * 2.0), total - s)
            if n <= 0:
                continue
            t = np.arange(n) / rate
            env = np.exp(-decay * t) * np.minimum(1, t * 60)
            out[s:s + n] += vol * env * (np.sin(2 * math.pi * freq * t) + 0.3 * np.sin(4 * math.pi * freq * t))
        fade = int(rate * 0.02)
        out[:fade] *= np.linspace(0, 1, fade)
        out[-fade:] *= np.linspace(1, 0, fade)
        return out / max(1.0, float(np.abs(out).max()) / 0.6)

    beat = 0.5
    c, e, g, a = 261.63, 329.63, 392.0, 440.0
    hub_notes = []
    for bar, chord in enumerate(((c, e, g, e), (a / 2, c, e, c), (174.61, a / 2, c, a / 2), (196.0, 246.94, 293.66, 246.94))):
        for i, f in enumerate(chord):
            hub_notes.append((bar * 4 + i, f))
    write_wav(FILES['music_hub'], loop(hub_notes, beat, 16 * beat))
    low = [(0, 110.0), (4, 130.81), (8, 98.0), (12, 123.47)]
    pad = []
    for start, f in low:
        pad += [(start, f), (start + 1, f * 2), (start + 2, f * 3)]
    write_wav(FILES['music_cinema'], loop(pad, beat * 1.0, 16 * beat, 0.26, 1.2))


def main():
    ASSETS.mkdir(exist_ok=True)
    make_images()
    make_sounds()
    path = ASSETS / 'guide_project.json'
    path.write_text(json.dumps(project(), ensure_ascii=False, indent=2), encoding='utf-8')
    print('Гайд создан:', path)


if __name__ == '__main__':
    main()
