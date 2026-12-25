from engine.areas import bounds, grow, has_grow

def screen_box(a, e):
    t = a.world.map['tile_size']
    z = a.zoom
    left, top, w, h = bounds(e)
    x = round((left * t - a.cx) * z)
    y = round((top * t - a.cy) * z)
    side = max(8, round(t * z))
    if has_grow(e):
        gl, gt, gr, gb = grow(e)
        x = round(((left - gl) * t - a.cx) * z)
        y = round(((top - gt) * t - a.cy) * z)
        x2 = round(((left + w + gr) * t - a.cx) * z)
        y2 = round(((top + h + gb) * t - a.cy) * z)
        return (x, y, max(x2, x + 8), max(y2, y + 8))
    return (x, y, x + side * w, y + side * h)
