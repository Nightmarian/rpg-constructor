import json
import os
import sys
from collections import deque
from pathlib import Path


class Flag:

    def __init__(self, value):
        self.value = bool(value)

    def get(self):
        return self.value


def find_game_dir(root):
    """Папка игры: --game <папка> или game/game.json рядом с exe."""
    if '--game' in sys.argv:
        index = sys.argv.index('--game')
        if index + 1 < len(sys.argv):
            folder = Path(sys.argv[index + 1])
            if (folder / 'game.json').is_file():
                return folder.resolve()
    if getattr(sys, 'frozen', False):
        folder = Path(sys.executable).resolve().parent / 'game'
        if (folder / 'game.json').is_file():
            return folder
    return None


def saves_folder(game_dir, game_id):
    base = Path(game_dir).parent / 'saves'
    try:
        base.mkdir(parents=True, exist_ok=True)
        probe = base / '.write_test'
        probe.write_text('ok', encoding='utf-8')
        probe.unlink()
        return base
    except Exception:
        root = Path(os.environ.get('APPDATA') or Path.home()) / 'RPG-Constructor' / 'games' / game_id / 'saves'
        root.mkdir(parents=True, exist_ok=True)
        return root


def resolve_assets(project, game_dir):
    from engine.game_export import walk, PREFIX
    base = Path(game_dir)

    def visit(value):
        if value.startswith(PREFIX) and not os.path.isabs(value):
            target = base / value
            if target.is_file():
                return str(target.resolve())
        return None
    walk(project, visit)


class PlayerApp:
    """Минимальный «хозяин» для окна игры без редактора."""

    def __init__(self, game_dir, root, log, log_path):
        import tkinter as tk
        from project import storage
        from engine.scene import Scene
        from engine.world import World
        from engine import saves
        self.game_dir = Path(game_dir)
        self.meta = json.loads((self.game_dir / 'game.json').read_text(encoding='utf-8'))
        self.title = str(self.meta.get('title') or 'Игра')
        self.root = Path(root)
        self.log = log
        self.log_path = log_path
        self.records = deque(maxlen=100)
        self.window = tk.Tk()
        self.window.withdraw()
        self.window.title(self.title)
        self.path = self.game_dir / 'project.json'
        self.project = storage.load(self.path, self.root)
        resolve_assets(self.project, self.game_dir)
        saves.PLAYER['folder'] = saves_folder(self.game_dir, str(self.meta.get('game_id') or 'game'))
        self.scene = Scene(self.root, self.project)
        self.world = World(self.root, self.project)
        from project.translations import choose as choose_language
        from engine import language as game_language
        self.world.language = game_language.resolve(self.project, game_language.read())
        game_language.set_current(self.world.language)
        type(self.world).default_language = self.world.language
        log.info('Язык игры: %s', self.world.language)
        log.info('tr-тест: %s | %s | %s', self.world.language, list((self.world.project.get('translations') or {}).keys()), self.world.tr('Да'))
        self.collisions = Flag(True)
        self.gpu = None
        log.info('Игра: %s | id=%s | сохранения: %s', self.title, self.meta.get('game_id'), saves.PLAYER['folder'])

    def apply_icon(self):
        file = self.game_dir / 'icon.png'
        if not file.is_file():
            return
        try:
            import pygame
            from PIL import Image
            image = Image.open(file).convert('RGBA')
            surface = pygame.image.frombytes(image.tobytes(), image.size, 'RGBA')
            self.gpu.window.set_icon(surface)
        except Exception:
            self.log.exception('Window icon')

    def watch(self):
        if self.gpu is None or not self.gpu.running:
            self.window.quit()
            return
        self.window.after(200, self.watch)

    def run(self):
        from engine.gpu_window import GpuGame
        settings = dict(backend='gpu', fps_mode='auto', fps_value=60, vsync=True, stats=False, ask=False, fullscreen=bool(self.meta.get('fullscreen', False)))
        self.gpu = GpuGame(self, settings)
        try:
            self.gpu.window.title = self.title
        except Exception:
            pass
        self.gpu.hint_until = 0.0
        self.apply_icon()
        self.gpu.open_screen_recorder = lambda: None
        self.window.after(200, self.watch)
        self.window.mainloop()
        try:
            self.window.destroy()
        except Exception:
            pass


def run_game(game_dir, root, log, log_path, version=''):
    log.info('Режим игры: %s (редактор %s)', game_dir, version)
    PlayerApp(game_dir, root, log, log_path).run()
    return 0
