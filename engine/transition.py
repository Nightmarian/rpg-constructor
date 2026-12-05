class Transition:
    MOVING = ('out', 'in', 'to_black', 'from_black', 'flash')

    def __init__(self):
        self.phase = 'idle'
        self.elapsed = 0.0
        self.duration = 0.25
        self.command = None

    @property
    def active(self):
        return self.phase in self.MOVING

    @property
    def holding(self):
        return self.phase == 'black'

    @property
    def alpha(self):
        if self.phase == 'idle':
            return 0.0
        if self.phase == 'black':
            return 1.0
        ratio = min(1.0, max(0.0, self.elapsed / self.duration))
        return ratio if self.phase in ('out', 'to_black') else 1.0 - ratio

    @property
    def flash_alpha(self):
        if self.phase != 'flash':
            return 0.0
        ratio = min(1.0, max(0.0, self.elapsed / self.duration))
        return 1.0 - abs(2.0 * ratio - 1.0)

    def start(self, command, duration):
        self.command = dict(command)
        self.duration = max(0.001, duration)
        self.elapsed = 0.0
        self.phase = 'out'

    def fade_out(self, duration):
        """Затемнить экран и удерживать чёрный. True — идёт плавное затемнение."""
        if self.phase == 'black':
            return False
        if duration <= 0:
            self.phase = 'black'
            return False
        self.duration = max(0.001, duration)
        self.elapsed = 0.0
        self.phase = 'to_black'
        return True

    def fade_in(self, duration):
        """Осветлить экран. Если экран чёрный — плавное появление, иначе белая вспышка."""
        if self.phase == 'black':
            if duration <= 0:
                self.phase = 'idle'
                return False
            self.duration = max(0.001, duration)
            self.elapsed = 0.0
            self.phase = 'from_black'
            return True
        if duration <= 0:
            return False
        self.duration = max(0.001, duration)
        self.elapsed = 0.0
        self.phase = 'flash'
        return True

    def update(self, dt, commit):
        if not self.active:
            return False
        self.elapsed = min(self.duration, self.elapsed + max(0.0, dt))
        if self.elapsed + 1e-09 < self.duration:
            return False
        if self.phase == 'out':
            commit(self.command)
            self.phase = 'in'
            self.elapsed = 0.0
            return False
        finished = self.phase
        self.phase = 'black' if finished == 'to_black' else 'idle'
        self.elapsed = 0.0
        self.command = None
        return True
