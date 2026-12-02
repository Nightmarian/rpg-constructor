from PIL import ImageFont
from engine.dialogue_style import resolve

def path(root, p):
    return p.get('font') or str(root / 'assets' / 'DejaVuSans.ttf')

def pages(root, p, name, text, override=None):
    style = resolve(p, override)
    font = ImageFont.truetype(path(root, p), int(p['font_size']))
    limit = 960 - 4 * style['margin'] - 14
    lines = []
    for paragraph in text.replace('\r', '').split('\n'):
        line = ''
        for word in paragraph.split(' '):
            candidate = line + ' ' + word if line else word
            if font.getlength(candidate) <= limit:
                line = candidate
                continue
            if line:
                lines.append(line)
                line = ''
            for ch in word:
                if line and font.getlength(line + ch) > limit:
                    lines.append(line)
                    line = ''
                line += ch
        lines.append(line)
    count = max(1, int((style['height'] - 56) / (p['font_size'] * 1.3)))
    return [dict(name=name, lines=lines[i:i + count], style=dict(style)) for i in range(0, len(lines), count)]
