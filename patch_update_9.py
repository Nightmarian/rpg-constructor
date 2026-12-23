# -*- coding: utf-8 -*-
"""Обновление 9: журнал ошибок рядом с exe.
Запуск: python patch_update_9.py (из корня проекта, рядом с main.py).

Каждая правка проверяется отдельно. Если место правки не найдено, эта правка пропускается
и выводится сообщение; остальные применяются. Старые файлы сохраняются в _backup/.
"""
import os
import sys
import shutil
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP = os.path.join(ROOT, "_backup", datetime.now().strftime("%Y%m%d-%H%M%S") + "_update9")

NEW_FILES = {'main.py': "import os\nimport sys\nAPP_VERSION = '1.5.0'\n\nif sys.stdout is None:\n    sys.stdout = open(os.devnull, 'w')\nif sys.stderr is None:\n    sys.stderr = open(os.devnull, 'w')\n\nif len(sys.argv) > 1 and sys.argv[1] == '--recap':\n    sys.argv.pop(1)\n    from recap.cli import main\n    sys.exit(main())\n\nif len(sys.argv) > 1 and sys.argv[1] == '--recorder':\n    from screen_recorder.recorder_app import RecorderApp\n    RecorderApp().run()\n    sys.exit(0)\n\nimport logging\nimport platform\nfrom pathlib import Path\nfrom datetime import datetime\nfrom collections import deque\nROOT = Path(__file__).resolve().parent\nRECORDS = deque(maxlen=3000)\n\nclass Buffer(logging.Handler):\n\n    def emit(self, r):\n        RECORDS.extend(self.format(r).splitlines())\n\ndef main():\n    from support.crashlog import log_folder, install, fatal_dialog\n    folder = log_folder(ROOT)\n    path = folder / (datetime.now().strftime('session_%Y%m%d_%H%M%S_%f') + '.log')\n    log = logging.getLogger('rpg')\n    log.setLevel(logging.INFO)\n    fmt = logging.Formatter('%(asctime)s %(levelname)s %(message)s')\n    for h in (logging.FileHandler(path, encoding='utf-8'), logging.StreamHandler(), Buffer()):\n        h.setFormatter(fmt)\n        log.addHandler(h)\n    try:\n        log.info('RPG Constructor %s | %s', APP_VERSION, platform.platform())\n        install(log, folder, path)\n        from support.dpi import configure\n        configure(log)\n        from editor.app import App\n        App(ROOT, log, RECORDS, path).run()\n    except Exception:\n        log.exception('Fatal error')\n        fatal_dialog(path)\n        return 1\n    return 0\nif __name__ == '__main__':\n    raise SystemExit(main())\n", 'support/crashlog.py': 'import atexit\nimport faulthandler\nimport os\nimport sys\nimport threading\nimport traceback\nfrom pathlib import Path\n\nKEEP = 20\n\n\ndef app_dir(root):\n    """Папка рядом с exe (в собранной версии) или корень проекта (при запуске из исходников)."""\n    if getattr(sys, \'frozen\', False):\n        return Path(sys.executable).resolve().parent\n    return Path(root)\n\n\ndef _writable(folder):\n    try:\n        folder.mkdir(parents=True, exist_ok=True)\n        probe = folder / \'.write_test\'\n        probe.write_text(\'ok\', encoding=\'utf-8\')\n        probe.unlink()\n        return True\n    except Exception:\n        return False\n\n\ndef log_folder(root):\n    """logs рядом с exe; если туда писать нельзя - %APPDATA%\\\\RPG-Constructor\\\\logs."""\n    folder = app_dir(root) / \'logs\'\n    if not _writable(folder):\n        base = os.environ.get(\'APPDATA\') or os.path.expanduser(\'~\')\n        folder = Path(base) / \'RPG-Constructor\' / \'logs\'\n        folder.mkdir(parents=True, exist_ok=True)\n    os.environ[\'RPGC_LOG_DIR\'] = str(folder)\n    return folder\n\n\ndef prune(folder, keep=KEEP):\n    for pattern in (\'session_*.log\', \'fault_*.log\'):\n        files = sorted(folder.glob(pattern))\n        for old in files[:-keep]:\n            try:\n                old.unlink()\n            except Exception:\n                pass\n\n\ndef install(log, folder, session):\n    prune(folder)\n    for stream in (\'stdout\', \'stderr\'):\n        if getattr(sys, stream) is None:\n            setattr(sys, stream, open(os.devnull, \'w\'))\n    fault = None\n    fault_path = folder / (Path(session).stem.replace(\'session_\', \'fault_\', 1) + \'.log\')\n    try:\n        fault = open(fault_path, \'w\', encoding=\'utf-8\')\n        faulthandler.enable(file=fault, all_threads=True)\n    except Exception:\n        log.warning(\'faulthandler не включён: %s\', traceback.format_exc())\n        fault = None\n\n    def close_fault():\n        if fault is None:\n            return\n        try:\n            faulthandler.disable()\n            fault.close()\n            if fault_path.stat().st_size == 0:\n                fault_path.unlink()\n        except Exception:\n            pass\n\n    atexit.register(close_fault)\n\n    def on_error(kind, value, tb):\n        if issubclass(kind, KeyboardInterrupt):\n            sys.__excepthook__(kind, value, tb)\n            return\n        log.critical(\'Необработанная ошибка\', exc_info=(kind, value, tb))\n\n    def on_thread_error(args):\n        if args.exc_type is SystemExit:\n            return\n        name = args.thread.name if args.thread else \'?\'\n        log.error(\'Ошибка в потоке %s\', name, exc_info=(args.exc_type, args.exc_value, args.exc_traceback))\n\n    sys.excepthook = on_error\n    threading.excepthook = on_thread_error\n    try:\n        import tkinter\n\n        def on_tk_error(self, kind, value, tb):\n            log.error(\'Ошибка в обработчике интерфейса\', exc_info=(kind, value, tb))\n\n        tkinter.Tk.report_callback_exception = on_tk_error\n    except Exception:\n        pass\n    log.info(\'Журналы: %s | frozen=%s\', folder, bool(getattr(sys, \'frozen\', False)))\n\n\ndef fatal_dialog(session):\n    try:\n        import tkinter\n        from tkinter import messagebox\n        root = tkinter.Tk()\n        root.withdraw()\n        messagebox.showerror(\'RPG Constructor\', \'Программа завершилась с ошибкой.\\n\\nПодробности записаны в файл:\\n%s\' % session)\n        root.destroy()\n    except Exception:\n        pass\n'}

GROUPS = {'engine/music.py': [{'name': 'music.log в общую папку logs', 'marker': 'RPGC_LOG_DIR', 'ops': [('exact', "            folder = os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'RPG-Constructor')\n", "            folder = os.environ.get('RPGC_LOG_DIR') or os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'RPG-Constructor')\n")]}]}


def find_one(lines, stripped):
    hits = [i for i, line in enumerate(lines) if line.strip() == stripped]
    return hits[0] if len(hits) == 1 else None


def indented(lines, base):
    return [(base + line) if line else "" for line in lines]


def apply_group(text, group):
    work = text
    for op in group["ops"]:
        kind = op[0]
        if kind == "exact":
            if work.count(op[1]) != 1:
                return None
            work = work.replace(op[1], op[2], 1)
            continue
        lines = work.split("\n")
        index = find_one(lines, op[1])
        if index is None:
            return None
        base = lines[index][: len(lines[index]) - len(lines[index].lstrip())]
        new = indented(op[2], base)
        if kind == "line_after":
            lines[index + 1:index + 1] = new
        elif kind == "line_before":
            lines[index:index] = new
        elif kind == "line_replace":
            lines[index:index + 1] = new
        work = "\n".join(lines)
    return work


def main():
    if not os.path.isfile(os.path.join(ROOT, "main.py")):
        print("Положи этот файл в корень проекта (рядом с main.py).")
        return 1
    os.makedirs(BACKUP, exist_ok=True)
    failed = 0
    for rel, groups in GROUPS.items():
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            print("  НЕТ ФАЙЛА    ", rel)
            failed += 1
            continue
        with open(path, encoding="utf-8", newline="") as f:
            raw = f.read()
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        changed = False
        for group in groups:
            if group["marker"] in text:
                print("  уже внесено  ", rel, "-", group["name"])
                continue
            result = apply_group(text, group)
            if result is None:
                print("  ПРОПУЩЕНО    ", rel, "-", group["name"], "(место правки не найдено)")
                failed += 1
                continue
            text = result
            changed = True
            print("  внесено      ", rel, "-", group["name"])
        if changed:
            dst = os.path.join(BACKUP, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "w", encoding="utf-8", newline="") as f:
                f.write(raw)
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text.replace("\n", "\r\n") if crlf else text)
    for rel, content in NEW_FILES.items():
        path = os.path.join(ROOT, rel)
        if os.path.isfile(path):
            dst = os.path.join(BACKUP, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(path, dst)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(content)
        print("  записан      ", rel)
    print("\nГотово. Копии прежних файлов: " + BACKUP)
    if failed:
        print("Пропущено правок: %d. Пришли ассистенту этот текст и файл, где не нашлось место." % failed)
    return 0


if __name__ == "__main__":
    code = main()
    sys.exit(code)
