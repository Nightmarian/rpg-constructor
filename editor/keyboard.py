"""Ctrl+C / Ctrl+V / Ctrl+X в полях ввода при любой раскладке клавиатуры."""

CLASSES = ('Entry', 'TEntry', 'Text', 'TCombobox', 'Spinbox', 'TSpinbox')
EVENTS = {67: '<<Copy>>', 86: '<<Paste>>', 88: '<<Cut>>'}
LATIN = ('c', 'v', 'x')


def _shortcut(event):
    if not event.state & 0x4:
        return None
    if str(event.keysym).lower() in LATIN:
        return None
    name = EVENTS.get(event.keycode)
    if name is None:
        return None
    try:
        event.widget.event_generate(name)
    except Exception:
        return None
    return 'break'


def install(widget):
    for name in CLASSES:
        widget.bind_class(name, '<Control-KeyPress>', _shortcut, add='+')
