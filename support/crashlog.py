import atexit
import faulthandler
import os
import sys
import threading
import traceback
from pathlib import Path

KEEP = 20


def app_dir(root):
    """Папка рядом с exe (в собранной версии) или корень проекта (при запуске из исходников)."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(root)


def _writable(folder):
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / '.write_test'
        probe.write_text('ok', encoding='utf-8')
        probe.unlink()
        return True
    except Exception:
        return False


def log_folder(root):
    """logs рядом с exe; если туда писать нельзя - %APPDATA%\\RPG-Constructor\\logs."""
    folder = app_dir(root) / 'logs'
    if not _writable(folder):
        base = os.environ.get('APPDATA') or os.path.expanduser('~')
        folder = Path(base) / 'RPG-Constructor' / 'logs'
        folder.mkdir(parents=True, exist_ok=True)
    os.environ['RPGC_LOG_DIR'] = str(folder)
    cache = folder.parent / 'cache' / 'audio'
    if _writable(cache):
        os.environ['RPGC_CACHE_DIR'] = str(cache)
        prune_cache(cache)
    return folder


def prune_cache(folder, limit=600 * 1024 * 1024):
    """Кэш преобразованных звуков: удаляем самые старые файлы, если он вырос больше limit."""
    try:
        files = [(p.stat().st_atime, p.stat().st_size, p) for p in folder.glob('*.wav')]
        total = sum(item[1] for item in files)
        for _, size, path in sorted(files, key=lambda item: item[0]):
            if total <= limit:
                break
            path.unlink()
            total -= size
        for part in folder.glob('*.part.wav'):
            part.unlink()
    except Exception:
        pass


def prune(folder, keep=KEEP):
    for pattern in ('session_*.log', 'fault_*.log'):
        files = sorted(folder.glob(pattern))
        for old in files[:-keep]:
            try:
                old.unlink()
            except Exception:
                pass


def install(log, folder, session):
    prune(folder)
    for stream in ('stdout', 'stderr'):
        if getattr(sys, stream) is None:
            setattr(sys, stream, open(os.devnull, 'w'))
    fault = None
    fault_path = folder / (Path(session).stem.replace('session_', 'fault_', 1) + '.log')
    try:
        fault = open(fault_path, 'w', encoding='utf-8')
        faulthandler.enable(file=fault, all_threads=True)
    except Exception:
        log.warning('faulthandler не включён: %s', traceback.format_exc())
        fault = None

    def close_fault():
        if fault is None:
            return
        try:
            faulthandler.disable()
            fault.close()
            if fault_path.stat().st_size == 0:
                fault_path.unlink()
        except Exception:
            pass

    atexit.register(close_fault)

    def on_error(kind, value, tb):
        if issubclass(kind, KeyboardInterrupt):
            sys.__excepthook__(kind, value, tb)
            return
        log.critical('Необработанная ошибка', exc_info=(kind, value, tb))

    def on_thread_error(args):
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread else '?'
        log.error('Ошибка в потоке %s', name, exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = on_error
    threading.excepthook = on_thread_error
    try:
        import tkinter

        def on_tk_error(self, kind, value, tb):
            log.error('Ошибка в обработчике интерфейса', exc_info=(kind, value, tb))

        tkinter.Tk.report_callback_exception = on_tk_error
    except Exception:
        pass
    log.info('Журналы: %s | frozen=%s', folder, bool(getattr(sys, 'frozen', False)))


def fatal_dialog(session):
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror('RPG Constructor', 'Программа завершилась с ошибкой.\n\nПодробности записаны в файл:\n%s' % session)
        root.destroy()
    except Exception:
        pass
