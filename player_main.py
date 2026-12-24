import os
import sys
APP_VERSION = 'player'

if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')

import logging
import platform
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent


def main():
    from support.crashlog import log_folder, install, fatal_dialog
    folder = log_folder(ROOT)
    path = folder / (datetime.now().strftime('session_%Y%m%d_%H%M%S_%f') + '.log')
    log = logging.getLogger('rpg')
    log.setLevel(logging.INFO)
    fmt = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
    for handler in (logging.FileHandler(path, encoding='utf-8'), logging.StreamHandler()):
        handler.setFormatter(fmt)
        log.addHandler(handler)
    try:
        log.info('RPG Player | %s', platform.platform())
        install(log, folder, path)
        from support.dpi import configure
        configure(log)
        from engine.player_app import find_game_dir, run_game
        game = find_game_dir(ROOT)
        if game is None:
            log.error('Папка game не найдена рядом с программой')
            try:
                import tkinter
                from tkinter import messagebox
                window = tkinter.Tk()
                window.withdraw()
                messagebox.showerror('RPG Player', 'Рядом с программой не найдена папка game с игрой.')
                window.destroy()
            except Exception:
                pass
            return 1
        return run_game(game, ROOT, log, path, APP_VERSION)
    except Exception:
        log.exception('Fatal error')
        fatal_dialog(path)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
