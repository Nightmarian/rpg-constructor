import math
VECTORS = {0: (0, 1), 1: (-1, 0), 2: (1, 0), 3: (0, -1)}
OPPOSITE = {0: 3, 3: 0, 1: 2, 2: 1}

def inside_polygon(poly, x, y):
    result = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            result = not result
        j = i
    return result

def _cross(ax, ay, bx, by, cx, cy):
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)

def _segments_cross(x1, y1, x2, y2, x3, y3, x4, y4):
    d1 = _cross(x3, y3, x4, y4, x1, y1)
    d2 = _cross(x3, y3, x4, y4, x2, y2)
    d3 = _cross(x1, y1, x2, y2, x3, y3)
    d4 = _cross(x1, y1, x2, y2, x4, y4)
    return d1 * d2 < 0 and d3 * d4 < 0

def polygon_blocks(poly, x, y, nx, ny):
    if len(poly) < 3 or inside_polygon(poly, x, y):
        return False
    if inside_polygon(poly, nx, ny):
        return True
    j = len(poly) - 1
    for i in range(len(poly)):
        if _segments_cross(x, y, nx, ny, poly[j][0], poly[j][1], poly[i][0], poly[i][1]):
            return True
        j = i
    return False

def frame_blocks(poly, x1, y1, x2, y2):
    if len(poly) < 3:
        return False
    if inside_polygon(poly, x1, y1) != inside_polygon(poly, x2, y2):
        return True
    j = len(poly) - 1
    for i in range(len(poly)):
        if _segments_cross(x1, y1, x2, y2, poly[j][0], poly[j][1], poly[i][0], poly[i][1]):
            return True
        j = i
    return False

def reach_blocked(m, x1, y1, x2, y2):
    for frame in m.get('reach_frames', ()):
        if frame_blocks(frame.get('points', ()), x1, y1, x2, y2):
            return True
    return False

def allowed(m, x, y, nx, ny):
    t = m['tile_size']
    a = (int(x // t), int(y // t))
    b = (int(nx // t), int(ny // t))
    if [*b] in m['blocked']:
        return False
    for left, top, right, bottom in m.get('_zones', ()):
        if left <= nx < right and top <= ny < bottom and (not (left <= x < right and top <= y < bottom)):
            return False
    for wall in m.get('walls', ()):
        if polygon_blocks(wall.get('points', ()), x, y, nx, ny):
            return False
    if a != b:
        dirs = []
        if b[0] > a[0]:
            dirs.append(2)
        if b[0] < a[0]:
            dirs.append(1)
        if b[1] > a[1]:
            dirs.append(0)
        if b[1] < a[1]:
            dirs.append(3)
        if any(([*a, d] in m.get('edges', []) for d in dirs)):
            return False
    for body in m.get('_bodies', []):
        bx, by, r = body
        if abs(nx - bx) < r and abs(ny - by) < r and (math.hypot(nx - bx, ny - by) <= math.hypot(x - bx, y - by)):
            return False
    return True
