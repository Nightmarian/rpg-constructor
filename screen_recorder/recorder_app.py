import os
import shutil
import signal
import subprocess
import sys
import time
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from pathlib import Path

try:
    import ctypes
    if sys.platform == 'win32':
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

if getattr(sys, 'frozen', False):
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent.parent

RECORDINGS = ROOT / 'recordings'
LOG_FILE = RECORDINGS / 'recorder.log'


def log(text):
    try:
        RECORDINGS.mkdir(exist_ok=True)
        with LOG_FILE.open('a', encoding='utf-8') as file:
            file.write(f'[{datetime.now():%Y-%m-%d %H:%M:%S}] {text}\n')
    except Exception:
        pass


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = shutil.which('ffmpeg')
        if exe:
            return exe
        return None


def normalize_audio(path):
    """Делает звук в готовом MP4 заметно громче и ровнее."""
    ff = ffmpeg_exe()
    if not ff or not path.exists():
        return

    temp = path.with_name(path.stem + '_loud.mp4')

    command = [
        ff,
        '-y',
        '-i', str(path),
        '-c:v', 'copy',
        '-af', 'volume=18dB,loudnorm=I=-12:TP=-1.0:LRA=7',
        '-c:a', 'aac',
        '-b:a', '192k',
        str(temp)
    ]

    log('Normalizing audio: ' + ' '.join(command))

    try:
        result = subprocess.run(
            command,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        )

        if result.returncode == 0 and temp.exists():
            path.unlink()
            temp.replace(path)
            log('Audio normalized: ' + str(path))
        else:
            log('Audio normalization failed\nSTDOUT:\n' + (result.stdout or '') + '\nSTDERR:\n' + (result.stderr or ''))
            if temp.exists():
                try:
                    temp.unlink()
                except Exception:
                    pass
    except Exception as exc:
        log('Audio normalization error: ' + repr(exc))
        if temp.exists():
            try:
                temp.unlink()
            except Exception:
                pass


class RecorderApp:
    def __init__(self):
        self.process = None
        self.last_f9 = 0.0
        self.countdown_active = False
        self.current_output = None
        self.window = tk.Tk()
        self.window.title('Запись игры')
        self.window.geometry('580x420')
        self.window.resizable(False, False)

        ttk.Label(self.window, text='Режим записи').pack(anchor='w', padx=14, pady=(16, 3))
        self.mode = tk.StringVar(value='game')

        ttk.Radiobutton(
            self.window,
            text='Окно игры — записать окно «Игра» и звук игры',
            value='window',
            variable=self.mode,
            command=self.update_hint
        ).pack(anchor='w', padx=14)

        ttk.Radiobutton(
            self.window,
            text='Полный экран — весь монитор',
            value='monitor',
            variable=self.mode,
            command=self.update_hint
        ).pack(anchor='w', padx=14)

        ttk.Radiobutton(
            self.window,
            text='Полный экран — только игра 16:9',
            value='game',
            variable=self.mode,
            command=self.update_hint
        ).pack(anchor='w', padx=14)

        ttk.Label(self.window, text='Название окна игры').pack(anchor='w', padx=14, pady=(14, 3))
        self.title_var = tk.StringVar(value='Игра')
        ttk.Entry(self.window, textvariable=self.title_var, width=48).pack(fill='x', padx=14)

        self.hint = tk.StringVar(
            value=(
                'Будет записана центральная область 1920×1080 — только игра, без чёрных полос.\n'
                'Глобальная клавиша F9: начать или остановить запись.\n'
                'Перед стартом будет 3-секундный отсчёт.\n'
                'После остановки звук автоматически усиливается.'
            )
        )
        ttk.Label(self.window, textvariable=self.hint, wraplength=520, justify='left').pack(
            anchor='w', padx=14, pady=10
        )

        self.status = tk.StringVar(value='Готово к записи')
        ttk.Label(self.window, textvariable=self.status, anchor='w').pack(fill='x', padx=14)

        buttons = ttk.Frame(self.window)
        buttons.pack(fill='x', padx=14, pady=16)

        self.start_button = ttk.Button(buttons, text='Начать запись', command=self.start_countdown)
        self.start_button.pack(side='left', padx=(0, 6))

        self.stop_button = ttk.Button(buttons, text='Стоп', command=self.stop, state='disabled')
        self.stop_button.pack(side='left', padx=6)

        ttk.Button(buttons, text='Открыть папку', command=self.open_folder).pack(side='left', padx=6)
        ttk.Button(buttons, text='Показать лог', command=self.show_log).pack(side='left', padx=6)

        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.register_hotkey()

    def register_hotkey(self):
        try:
            import keyboard
            keyboard.add_hotkey(
                'f9',
                lambda: self.window.after(0, self.toggle_once)
            )
            log('F9 hotkey registered')
        except Exception as exc:
            self.status.set('F9 недоступна: ' + str(exc))
            log('F9 hotkey error: ' + repr(exc))

    def toggle_once(self):
        now = time.monotonic()

        if now - self.last_f9 < 3.0:
            return

        if self.countdown_active:
            return

        self.last_f9 = now
        self.toggle()

    def update_hint(self):
        if self.mode.get() == 'window':
            self.hint.set(
                'Будет записано окно игры и звук игры. Микрофон не записывается.\n'
                'Глобальная клавиша F9: начать или остановить запись.\n'
                'Перед стартом будет 3-секундный отсчёт.\n'
                'После остановки звук автоматически усиливается.'
            )
        elif self.mode.get() == 'monitor':
            self.hint.set(
                'Будет записан весь монитор в разрешении 1920×1200 и системный звук.\n'
                'Глобальная клавиша F9: начать или остановить запись.\n'
                'Перед стартом будет 3-секундный отсчёт.\n'
                'После остановки звук автоматически усиливается.'
            )
        else:
            self.hint.set(
                'Будет записана центральная область 1920×1080 — только игра, без чёрных полос.\n'
                'Глобальная клавиша F9: начать или остановить запись.\n'
                'Перед стартом будет 3-секундный отсчёт.\n'
                'После остановки звук автоматически усиливается.'
            )

    def recap_command(self):
        if getattr(sys, 'frozen', False):
            return [sys.executable, '--recap']

        python_exe = ROOT / '.venv' / 'Scripts' / 'python.exe'
        if not python_exe.exists():
            raise RuntimeError(
                'Не найден Python виртуального окружения.\n'
                'Ожидаемый путь:\n'
                + str(python_exe)
            )
        return [
            str(python_exe),
            '-c',
            'import sys; from recap.cli import main; sys.exit(main())'
        ]

    def show_log(self):
        try:
            text = LOG_FILE.read_text(encoding='utf-8') if LOG_FILE.exists() else 'Лог пока пуст.'
        except Exception as exc:
            text = str(exc)

        win = tk.Toplevel(self.window)
        win.title('Лог recorder')
        win.geometry('760x520')

        box = tk.Text(win, wrap='word')
        box.pack(fill='both', expand=True, padx=10, pady=10)
        box.insert('1.0', text)
        box.config(state='disabled')

    def toggle(self):
        if self.process and self.process.poll() is None:
            self.stop()
        else:
            self.start_countdown()

    def start_countdown(self):
        if self.process and self.process.poll() is None:
            return

        if self.countdown_active:
            return

        self.countdown_active = True
        self.window.withdraw()
        self.countdown(3)

    def countdown(self, seconds):
        if seconds <= 0:
            self.countdown_active = False
            self.start()
            return

        self.notify('Запись через ' + str(seconds) + '...', 'Окно записи скрыто. Переключись в игру.')
        self.window.after(1000, lambda: self.countdown(seconds - 1))

    def start(self):
        if self.process and self.process.poll() is None:
            return

        title = self.title_var.get().strip()
        if self.mode.get() == 'window' and not title:
            self.window.deiconify()
            messagebox.showerror('Запись', 'Введите название окна игры.', parent=self.window)
            return

        try:
            command = self.recap_command()
        except Exception as exc:
            self.window.deiconify()
            messagebox.showerror('Запись', str(exc), parent=self.window)
            log('Recorder not found: ' + repr(exc))
            return

        RECORDINGS.mkdir(exist_ok=True)
        output = RECORDINGS / ('screen_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.mp4')
        self.current_output = output

        if self.mode.get() == 'window':
            full = command + [
                'record',
                '--window-title', title,
                '--output', str(output)
            ]
        elif self.mode.get() == 'monitor':
            full = command + [
                'record',
                '--output', str(output)
            ]
        else:
            full = command + [
                'record',
                '--crop-size', '1920x1080',
                '--crop-position', 'middle',
                '--output', str(output)
            ]

        log('Starting recorder: ' + ' '.join(full))

        try:
            self.process = subprocess.Popen(
                full,
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )
        except Exception as exc:
            self.window.deiconify()
            messagebox.showerror('Запись', 'Не удалось начать запись:\n' + str(exc), parent=self.window)
            log('Popen error: ' + repr(exc))
            return

        self.status.set('ЗАПИСЬ: ' + output.name)
        self.start_button.config(state='disabled')
        self.stop_button.config(state='normal')
        self.notify('Запись началась', 'Нажми F9, чтобы остановить запись.')

        self.window.after(1000, self.check_process)

    def check_process(self):
        if not self.process:
            return

        code = self.process.poll()
        if code is None:
            self.window.after(1000, self.check_process)
            return

        stdout, stderr = self.process.communicate()
        self.process = None
        self.start_button.config(state='normal')
        self.stop_button.config(state='disabled')

        log(f'Recorder exited with code {code}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}')

        if code == 0:
            self.status.set('Улучшаю звук...')
            self.window.after(100, self.finish_success)
        else:
            message = (stderr or stdout or 'Неизвестная ошибка.').strip()
            message += (
                '\n\nКод завершения: ' + str(code)
                + '\nЛог: ' + str(LOG_FILE)
            )
            self.status.set('Ошибка записи. Открой лог.')
            self.window.deiconify()
            messagebox.showerror('Ошибка записи', message, parent=self.window)

    def finish_success(self):
        output = self.current_output

        if output and output.exists():
            normalize_audio(output)

        self.status.set('Запись завершена. Файл в папке recordings.')
        self.window.deiconify()
        self.notify('Запись остановлена', 'Файл сохранён в папке recordings.')

    def stop(self):
        if not self.process or self.process.poll() is not None:
            return

        try:
            self.process.send_signal(signal.CTRL_C_EVENT)
            self.process.wait(timeout=5)
        except Exception:
            pass

        if self.process.poll() is None:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    pass

        stdout, stderr = self.process.communicate()
        log(f'Recorder stopped\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}')

        self.process = None
        self.status.set('Улучшаю звук...')
        self.start_button.config(state='normal')
        self.stop_button.config(state='disabled')
        self.window.deiconify()

        self.last_f9 = time.monotonic()
        self.countdown_active = False

        self.window.after(100, self.finish_success)

    def notify(self, title, text):
        try:
            win = tk.Toplevel(self.window)
            win.overrideredirect(True)
            win.attributes('-topmost', True)

            width, height = 300, 100
            screen_w = self.window.winfo_screenwidth()
            screen_h = self.window.winfo_screenheight()
            win.geometry(
                f'{width}x{height}+{screen_w - width - 24}+{screen_h - height - 64}'
            )

            frame = ttk.Frame(win, padding=12)
            frame.pack(fill='both', expand=True)

            ttk.Label(frame, text=title, font=('Segoe UI', 11, 'bold')).pack(anchor='w')
            ttk.Label(frame, text=text, wraplength=270).pack(anchor='w', pady=(4, 0))
            win.after(900, win.destroy)
        except Exception:
            pass

    def open_folder(self):
        RECORDINGS.mkdir(exist_ok=True)
        os.startfile(str(RECORDINGS))

    def close(self):
        if self.process and self.process.poll() is None:
            if not messagebox.askyesno(
                'Запись',
                'Идёт запись. Остановить и выйти?',
                parent=self.window
            ):
                return
            self.stop()

        self.window.destroy()

    def run(self):
        self.window.mainloop()


if __name__ == '__main__':
    RecorderApp().run()
