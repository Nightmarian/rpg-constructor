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

POSES = {(1, 1): 4, (1, -1): 5, (-1, 1): 6, (-1, -1): 7}

def has_diagonals(settings):
    spec = settings.get('profiles', {}).get(settings.get('hero'))
    return bool(spec) and spec.get('kind') == 'character' and len(spec.get('counts', [])) in (6, 8)

def facing(current, dx, dy):
    horizontal = 2 if dx > 0 else 1
    vertical = 0 if dy > 0 else 3
    if dx and dy:
        return current if current in (horizontal, vertical) else horizontal
    return horizontal if dx else vertical

DIAGONAL_HOLD = 0.12

def hold_pose(player, dx, dy, dt, settings):
    if not has_diagonals(settings):
        return None
    if dx and dy:
        player.hold = 0.0
        return POSES[(dx, dy)]
    if player.pose is not None and player.hold + dt <= DIAGONAL_HOLD:
        px, py = next(k for k, v in POSES.items() if v == player.pose)
        if dx and dx == px or (dy and dy == py):
            player.hold += dt
            return player.pose
    return None

class Player:

    def __init__(self, pos):
        self.x, self.y = pos
        self.direction = 0
        self.pose = None
        self.phase = 0.0
        self.moving = False
        self.hold = 0.0

    def step(self, keys, dt, size, m, settings, collisions):
        dx = int('d' in keys or 'Right' in keys) - int('a' in keys or 'Left' in keys)
        dy = int('s' in keys or 'Down' in keys) - int('w' in keys or 'Up' in keys)
        if not (dx or dy):
            self.moving = False
            self.phase = 0.0
            return
        self.direction = facing(self.direction, dx, dy)
        self.pose = hold_pose(self, dx, dy, dt, settings)
        start_x, start_y = self.x, self.y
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
        moved = abs(self.x - start_x) + abs(self.y - start_y) > 0.01
        self.moving = moved
        if moved:
            self.phase += dt * settings['animation_fps']
        else:
            self.phase = 0.0

    def state(self):
        return dict(x=self.x, y=self.y, direction=self.pose if self.pose is not None else self.direction, phase=self.phase, moving=self.moving)
