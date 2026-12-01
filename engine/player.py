import math
from engine.passage import allowed

FOOT_RATIO = 0.3
FOOT_LIMIT = 0.45

def foot_width(settings, tile):
    spec = settings.get('profiles', {}).get(settings.get('hero'))
    if not spec:
        return 0.0
    width = spec.get('frame_size', [0, 0])[0] * spec.get('scale', 1.0)
    return max(0.0, min(FOOT_LIMIT * tile, FOOT_RATIO * width))

def clear(m, walls, foot, x, y, nx, ny):
    if not allowed(m, x, y, nx, ny):
        return False
    if foot:
        t = m['tile_size']
        for side in (-foot, foot):
            if [int((x + side) // t), int(y // t)] in m['blocked']:
                continue
            if not allowed(walls, x + side, y, nx + side, ny):
                return False
    return True

class Player:

    def __init__(self, pos):
        self.x, self.y = pos
        self.direction = 0
        self.phase = 0.0
        self.moving = False

    def step(self, keys, dt, size, m, settings, collisions):
        dx = int('d' in keys or 'Right' in keys) - int('a' in keys or 'Left' in keys)
        dy = int('s' in keys or 'Down' in keys) - int('w' in keys or 'Up' in keys)
        self.moving = bool(dx or dy)
        if not self.moving:
            self.phase = 0.0
            return
        self.direction = (2 if dx > 0 else 1) if dx else 0 if dy > 0 else 3
        self.phase += dt * settings['animation_fps']
        distance = settings['speed'] * dt
        steps = max(1, math.ceil(distance / max(1, m['tile_size'] / 4)))
        length = math.hypot(dx, dy)
        foot = foot_width(settings, m['tile_size']) if collisions else 0.0
        walls = dict(m, _bodies=()) if foot else m
        for _ in range(steps):
            nx = max(16, min(max(16, size[0] - 16), self.x + dx / length * distance / steps))
            ny = max(4, min(max(4, size[1] - 4), self.y + dy / length * distance / steps))
            if not collisions or clear(m, walls, foot, self.x, self.y, nx, self.y):
                self.x = nx
            if not collisions or clear(m, walls, foot, self.x, self.y, self.x, ny):
                self.y = ny

    def state(self):
        return dict(x=self.x, y=self.y, direction=self.direction, phase=self.phase, moving=self.moving)
