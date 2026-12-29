from support.i18n import _
PALETTES = {'light': dict(bg='#edf0f4', panel='#ffffff', fg='#202a36', muted='#657284', field='#ffffff', stripe='#f2f5f9', branch='#dbe7f4', branch_fg='#1c344e', note='#3e6232', button='#f3f5f8', hover='#dce6f2', pressed='#c6d5e8', select='#c7dbf0', selected='#182432', disabled_bg='#e2e7ee'), 'dark': dict(bg='#252c36', panel='#2e3744', fg='#e6eaf2', muted='#a4afbf', field='#1f2630', stripe='#28313e', branch='#34475e', branch_fg='#e1efff', note='#bdd5a4', button='#303b4b', hover='#40516a', pressed='#263343', select='#365c83', selected='#ffffff', disabled_bg='#303744')}


def contrast(a, b):

    def luminance(color):
        v = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return sum((x * w for x, w in zip(v, (0.2126, 0.7152, 0.0722))))
    lo, hi = sorted((luminance(a), luminance(b)))
    return (hi + 0.05) / (lo + 0.05)


def colorref(color):
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return r | (g << 8) | (b << 16)


def is_dark(color):
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return (0.299 * r + 0.587 * g + 0.114 * b) < 128


def mix(a, b, t):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple((round(x + (y - x) * t) for x, y in zip(pa, pb)))


def build_palette(base, accent):
    """Тёмная палитра по основе и акценту. Контраст основных пар не ниже 4.5."""
    fg = mix('#ffffff', accent, 0.08)
    p = dict(bg=base, fg=fg, accent=accent, panel=mix(base, '#ffffff', 0.05), field=mix(base, '#000000', 0.45), stripe=mix(base, '#ffffff', 0.025), muted=mix(fg, base, 0.42), note=mix(accent, '#ffffff', 0.35), disabled_bg=mix(base, '#ffffff', 0.07), accent_dim=mix(base, accent, 0.55))

    def tint(share):
        while share > 0.02:
            color = mix(base, accent, share)
            if contrast(fg, color) >= 4.6:
                return color
            share -= 0.02
        return base
    p.update(button=tint(0.12), hover=tint(0.3), pressed=tint(0.2), branch=tint(0.22), branch_fg=fg)
    black, white = ('#000000', '#ffffff')
    p['select'] = accent
    p['selected'] = black if contrast(black, accent) >= contrast(white, accent) else white
    share = 0.0
    while contrast(p['selected'], p['select']) < 4.6 and share < 0.9:
        share += 0.05
        p['select'] = mix(accent, white if p['selected'] == black else black, share)
    return p


# ключ, название, основа, акцент
ACCENTS = [
    ('hacker', _('Хакер — зелёная'), '#040804', '#00e640'),
    ('lambda', _('Лямбда — оранжевая'), '#0a0704', '#ffa21f'),
    ('after_eight', _('После восьми — бирюзовая'), '#040a0a', '#1fe0c4'),
    ('gx_red', _('Неон — красная'), '#0a0507', '#ff2a3d'),
    ('gx_purple', _('Неон — фиолетовая'), '#09061a', '#8b5cf6'),
    ('gx_cyan', _('Неон — голубая'), '#04090f', '#00d8ff'),
    ('space_night', _('Космос — ночь'), '#050816', '#5aa9ff'),
    ('space_nebula', _('Космос — туманность'), '#0b0618', '#c15cff'),
    ('pink', _('Розовая'), '#0d0610', '#ff4fa3'),
]
for _key, _title, _base, _accent in ACCENTS:
    PALETTES[_key] = build_palette(_base, _accent)

THEME_TITLES = [('light', _('Светлая')), ('dark', _('Тёмная'))] + [(k, t) for k, t, _ignored, _ignored in ACCENTS]
