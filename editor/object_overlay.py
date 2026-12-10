from PIL import Image, ImageDraw
from engine.zones import object_zones
from editor.object_tools import definitions, draw_order, bounds

def draw(a, image):
    tool = a.tool.get() == 'object'
    if not (tool or a.obstacles.get()):
        return image
    z = a.zoom
    zones = object_zones(a.project, a.world.map)
    if zones:
        overlay = Image.new('RGBA', image.size)
        o = ImageDraw.Draw(overlay)
        for left, top, right, bottom in zones:
            rect = (round((left - a.cx) * z), round((top - a.cy) * z), round((right - a.cx) * z), round((bottom - a.cy) * z))
            o.rectangle(rect, fill=(255, 40, 80, 100), outline=(20, 8, 12, 255), width=7)
            o.rectangle(rect, outline=(255, 60, 110, 255), width=4)
        image = Image.alpha_composite(image.convert('RGBA'), overlay).convert('RGB')
    if not tool:
        return image
    d = ImageDraw.Draw(image)
    for _, _, o, od in draw_order(a.world.map, definitions(a.project)):
        box = bounds(a, o, od)
        if box is None:
            continue
        _, left, top, right, bottom = box
        chosen = o['id'] == a.selected_object
        rect = (round((left - a.cx) * z), round((top - a.cy) * z), round((right - a.cx) * z), round((bottom - a.cy) * z))
        d.rectangle(rect, outline='#55e5ff' if chosen else '#8aa0b8', width=3 if chosen else 1)
        ax = round((o['x'] - a.cx) * z)
        ay = round((o['y'] - a.cy) * z)
        d.line((ax - 8, ay, ax + 8, ay), fill='#ffffff', width=4)
        d.line((ax, ay - 8, ax, ay + 8), fill='#ffffff', width=4)
        d.line((ax - 7, ay, ax + 7, ay), fill='#ff2f6a', width=2)
        d.line((ax, ay - 7, ax, ay + 7), fill='#ff2f6a', width=2)
    return image
