from PIL import ImageDraw, ImageFont
from engine.passage import VECTORS
from editor.event_area import screen_box

def draw(a, image):
    from editor.obstacle_overlay import draw_obstacles
    from editor.object_overlay import draw as draw_objects
    from editor.wall_tools import draw_walls
    if a.obstacles.get():
        image = draw_obstacles(a, image)
        image = draw_walls(a, image)
    image = draw_objects(a, image)
    from editor.wall_tools import draw_reach
    image = draw_reach(a, image)
    d = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(a.root / 'assets' / 'DejaVuSans.ttf'), 13)
    for i, e in enumerate(a.world.map['events'], 1):
        chosen = a.selected == e['id']
        if not chosen and (not a.marks.get()):
            continue
        x, y, x2, y2 = screen_box(a, e)
        color = '#55e5ff' if chosen else '#ffce50'
        width = 5 if chosen else 3
        d.rectangle((x - 2, y - 2, x2 + 2, y2 + 2), outline='#18202b', width=width + 2)
        d.rectangle((x, y, x2, y2), outline=color, width=width)
        name = e.get('name', e['id'])
        text = f'{i}: {name}'
        bounds = d.textbbox((x + 4, y + 3), text, font=font)
        d.rectangle((bounds[0] - 2, bounds[1] - 2, bounds[2] + 3, bounds[3] + 2), fill='#18202b')
        d.text((x + 4, y + 3), text, font=font, fill=color)
        if chosen:
            for hx, hy in ((x, y), (x2, y), (x, y2), (x2, y2)):
                d.rectangle((hx - 9, hy - 9, hx + 9, hy + 9), fill='#55e5ff', outline='#18202b', width=3)
    return image
