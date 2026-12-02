from engine.areas import bounds

def screen_box(a, e):
    t = a.world.map['tile_size']
    z = a.zoom
    left, top, w, h = bounds(e)
    x = round((left * t - a.cx) * z)
    y = round((top * t - a.cy) * z)
    side = max(8, round(t * z))
    return (x, y, x + side * w, y + side * h)
