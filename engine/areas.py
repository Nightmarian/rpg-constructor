def size(event):
    return (event.get('w', 1), event.get('h', 1))

def is_area(event):
    w, h = size(event)
    return w > 1 or h > 1

def covers(event, ox, oy, cx, cy):
    w, h = size(event)
    return ox <= cx < ox + w and oy <= cy < oy + h

def rect(event, ox, oy, t):
    w, h = size(event)
    return (ox * t, oy * t, (ox + w) * t, (oy + h) * t)

def offset(event, ox, oy, t, x, y):
    left, top, right, bottom = rect(event, ox, oy, t)
    return (min(max(x, left), right) - x, min(max(y, top), bottom) - y)
