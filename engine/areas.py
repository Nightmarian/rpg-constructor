def size(event):
    return (event.get('w', 1), event.get('h', 1))

def shift(event):
    return (event.get('ox', 0), event.get('oy', 0))

def grow(event):
    g = event.get('grow')
    if not g:
        return (0, 0, 0, 0)
    return tuple(g)

def has_grow(event):
    return any(grow(event))

def is_area(event):
    w, h = size(event)
    return w > 1 or h > 1 or has_grow(event)

def bounds(event):
    w, h = size(event)
    ox, oy = shift(event)
    return (event['x'] - ox, event['y'] - oy, w, h)

def covers(event, ax, ay, cx, cy):
    w, h = size(event)
    ox, oy = shift(event)
    left = ax - ox
    top = ay - oy
    if has_grow(event):
        gl, gt, gr, gb = grow(event)
        return left - gl < cx + 1 and cx < left + w + gr and (top - gt < cy + 1) and (cy < top + h + gb)
    return left <= cx < left + w and top <= cy < top + h

def rect(event, ax, ay, t):
    w, h = size(event)
    ox, oy = shift(event)
    gl, gt, gr, gb = grow(event)
    return ((ax - ox - gl) * t, (ay - oy - gt) * t, (ax - ox + w + gr) * t, (ay - oy + h + gb) * t)

def contains_point(event, ax, ay, t, px, py):
    left, top, right, bottom = rect(event, ax, ay, t)
    return left <= px < right and top <= py < bottom

def offset(event, ax, ay, t, x, y):
    left, top, right, bottom = rect(event, ax, ay, t)
    return (min(max(x, left), right) - x, min(max(y, top), bottom) - y)
