import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N = 97

BLOCK = (
    "    if getattr(sys, 'frozen', False):\n"
    "        from tkinter import messagebox\n"
    "        messagebox.showinfo('Язык / Language', 'Язык сохранён. Закройте редактор и запустите его заново.\\nLanguage saved. Close the editor and start it again.', parent=a.window)\n"
    "        return\n"
)

path = ROOT / 'editor' / 'menus.py'
raw = path.read_bytes().decode('utf-8')
text = raw.replace('\r\n', '\n')
if text.count(BLOCK) == 0:
    print('Блок патча 94 не найден, ничего не менял. Возможно, он уже убран.')
    sys.exit(0)
if text.count(BLOCK) != 1:
    print('Найдено несколько совпадений, ничего не менял.')
    sys.exit(1)

backup = ROOT / ('_backup_patch%d' % N)
backup.mkdir(exist_ok=True)
shutil.copy2(str(path), str(backup / 'menus.py'))
text = text.replace(BLOCK, '')
if '\r\n' in raw:
    text = text.replace('\n', '\r\n')
path.write_bytes(text.encode('utf-8'))
print('Готово: автоперезапуск в exe снова включён.')