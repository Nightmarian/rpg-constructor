import re

DEFAULTS = dict(position='bottom', height=156, margin=24, text_color='#f0f3fa', name_color='#ebcc7d', box_color='#131927', border_color='#c1cfe6', border_width=2, radius=10, opacity=100, speed=0, face_size=120, face_side='left')
POSITIONS = ('bottom', 'center', 'top')
SIDES = ('left', 'right')
LIMITS = dict(height=(60, 400), margin=(0, 120), border_width=(0, 12), radius=(0, 60), opacity=(0, 100), speed=(0, 200), face_size=(32, 400))
OVERRIDES = ('position', 'text_color', 'name_color', 'speed', 'face_side', 'opacity', 'height', 'margin')
COLOR = re.compile('^#[0-9a-fA-F]{6}$')

def resolve(project, override=None):
    style = dict(DEFAULTS)
    style.update(project.get('dialogue_style') or {})
    style.update(override or {})
    return style

def rgb(value):
    return tuple((int(value[i:i + 2], 16) for i in (1, 3, 5)))

def check(style, override=False):
    if type(style) is not dict:
        raise ValueError('Invalid dialogue style')
    allowed = OVERRIDES if override else tuple(DEFAULTS)
    for key, value in style.items():
        if key not in allowed:
            raise ValueError('Unknown dialogue style key: ' + str(key))
        if key == 'position':
            if value not in POSITIONS:
                raise ValueError('Invalid dialogue position')
        elif key == 'face_side':
            if value not in SIDES:
                raise ValueError('Invalid avatar side')
        elif key.endswith('_color'):
            if type(value) is not str or not COLOR.match(value):
                raise ValueError('Invalid dialogue color: ' + str(key))
        else:
            low, high = LIMITS[key]
            if type(value) is not int or not low <= value <= high:
                raise ValueError('Invalid dialogue value: ' + str(key))
