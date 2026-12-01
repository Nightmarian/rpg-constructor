from PIL import ImageDraw
from editor.object_tools import definitions, draw_order, bounds

def draw(a, image):
    if a.tool.get() != 'object':
        return image
    d = ImageDraw.Draw(image)
    z = a.zoom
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
