import os
import sys
APP_VERSION = '1.8.0'

if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')

if len(sys.argv) > 1 and sys.argv[1] == '--recap':
    sys.argv.pop(1)
    from recap.cli import main
    sys.exit(main())

if len(sys.argv) > 1 and sys.argv[1] == '--recorder':
    from screen_recorder.recorder_app import RecorderApp
    RecorderApp().run()
    sys.exit(0)

import logging
import platform
from pathlib import Path
from datetime import datetime
from collections import deque
ROOT = Path(__file__).resolve().parent
if getattr(sys, 'frozen', False):
    try:
        import shutil
        _EXE_DIR = Path(sys.executable).resolve().parent
        _BUNDLE = Path(getattr(sys, '_MEIPASS', ROOT))
        _MARK = _EXE_DIR / 'assets' / '.bundle_version'
        if _BUNDLE != _EXE_DIR and (_BUNDLE / 'assets').is_dir():
            if not _MARK.is_file() or _MARK.read_text(encoding='utf-8').strip() != APP_VERSION:
                shutil.copytree(str(_BUNDLE / 'assets'), str(_EXE_DIR / 'assets'), dirs_exist_ok=True)
                _MARK.write_text(APP_VERSION, encoding='utf-8')
        (_EXE_DIR / 'projects').mkdir(exist_ok=True)
        if (_EXE_DIR / 'assets').is_dir():
            ROOT = _EXE_DIR
    except Exception:
        pass
RECORDS = deque(maxlen=3000)

class Buffer(logging.Handler):

    def emit(self, r):
        RECORDS.extend(self.format(r).splitlines())

def main():
    from support.crashlog import log_folder, install, fatal_dialog
    folder = log_folder(ROOT)
    path = folder / (datetime.now().strftime('session_%Y%m%d_%H%M%S_%f') + '.log')
    log = logging.getLogger('rpg')
    log.setLevel(logging.INFO)
    fmt = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
    for h in (logging.FileHandler(path, encoding='utf-8'), logging.StreamHandler(), Buffer()):
        h.setFormatter(fmt)
        log.addHandler(h)
    try:
        log.info('RPG Constructor %s | %s', APP_VERSION, platform.platform())
        install(log, folder, path)
        from support.dpi import configure
        configure(log)
        try:
            from editor.theme_preferences import load_language
            from support.i18n import setup as setup_language
            setup_language(ROOT, load_language(ROOT / 'editor_settings.json'), log)
        except Exception:
            log.exception('Language setup failed')
        from engine.player_app import find_game_dir, run_game
        game = find_game_dir(ROOT)
        if game is not None:
            return run_game(game, ROOT, log, path, APP_VERSION)
        from editor.app import App
        App(ROOT, log, RECORDS, path).run()
    except Exception:
        log.exception('Fatal error')
        fatal_dialog(path)
        return 1
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
