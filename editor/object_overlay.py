from PIL import ImageDraw
from engine.zones import object_zones
from editor.object_tools import definitions, draw_order, bounds

def draw(a, image):
    tool = a.tool.get() == 'object'
    if not (tool or a.marks.get()):
        return image
    d = ImageDraw.Draw(image)
    z = a.zoom
    for left, top, right, bottom in object_zones(a.project, a.world.map):
        d.rectangle((round((left - a.cx) * z), round((top - a.cy) * z), round((right - a.cx) * z), round((bottom - a.cy) * z)), outline='#ff5a5a', width=2)
    if not tool:
        return image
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
        d.line((ax - 7, ay, ax + 7, ay), fill='#ffcf55', width=2)
        d.line((ax, ay - 7, ax, ay + 7), fill='#ffcf55', width=2)
    return image
