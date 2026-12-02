def size(event):
    return (event.get('w', 1), event.get('h', 1))

def shift(event):
    return (event.get('ox', 0), event.get('oy', 0))

def is_area(event):
    w, h = size(event)
    return w > 1 or h > 1

def bounds(event):
    w, h = size(event)
    ox, oy = shift(event)
    return (event['x'] - ox, event['y'] - oy, w, h)

def covers(event, ax, ay, cx, cy):
    w, h = size(event)
    ox, oy = shift(event)
    left = ax - ox
    top = ay - oy
    return left <= cx < left + w and top <= cy < top + h

def rect(event, ax, ay, t):
    w, h = size(event)
    ox, oy = shift(event)
    return ((ax - ox) * t, (ay - oy) * t, (ax - ox + w) * t, (ay - oy + h) * t)

def offset(event, ax, ay, t, x, y):
    left, top, right, bottom = rect(event, ax, ay, t)
    return (min(max(x, left), right) - x, min(max(y, top), bottom) - y)
