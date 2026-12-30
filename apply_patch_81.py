import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N = 91

EDITS = [
    ("        if code == (a.project.get('main_language') or 'ru') or not isinstance(text, str):\n"
     "            return text\n"
     "        return menu_text(a.project, code, text)\n",
     "        if not isinstance(text, str):\n"
     "            return text\n"
     "        return menu_text(a.project, code, text)\n"),
    ("        code = editing_translation()\n"
     "        if not code:\n"
     "            return text\n"
     "        from engine.menu_words import menu_text\n"
     "        return menu_text(a.project, code, text)\n",
     "        code = editing_translation()\n"
     "        main = a.project.get('main_language') or 'ru'\n"
     "        if not code and main == 'ru':\n"
     "            return text\n"
     "        from engine.menu_words import menu_text\n"
     "        return menu_text(a.project, code or main, text)\n"),
]

path = ROOT / 'editor' / 'menu_ui.py'
raw = path.read_bytes().decode('utf-8')
text = raw.replace('\r\n', '\n')
if "menu_text(a.project, code or main, text)" in text:
    print('Уже применено.')
    sys.exit(0)
for old, new in EDITS:
    found = text.count(old)
    if found != 1:
        print('Не нашёл нужное место (найдено %d), ничего не менял:' % found)
        print(old[:90])
        sys.exit(1)

backup = ROOT / ('_backup_patch%d' % N)
backup.mkdir(exist_ok=True)
shutil.copy2(str(path), str(backup / 'menu_ui.py'))
for old, new in EDITS:
    text = text.replace(old, new)
if '\r\n' in raw:
    text = text.replace('\n', '\r\n')
path.write_bytes(text.encode('utf-8'))
print('Готово: список и свойства элементов показывают тот же язык, что предпросмотр.')