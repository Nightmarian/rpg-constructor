from engine.areas import size

def screen_box(a, e):
    t = a.world.map['tile_size']
    z = a.zoom
    w, h = size(e)
    x = round((e['x'] * t - a.cx) * z)
    y = round((e['y'] * t - a.cy) * z)
    side = max(8, round(t * z))
    return (x, y, x + side * w, y + side * h)
