import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REL = 'editor/command_view_model.py'
N = 86

HELPER = (
    "def _shown(p, text):\n"
    "    if not isinstance(p, dict):\n"
    "        return text\n"
    "    from support.i18n import current_language\n"
    "    from project import translations as tr_mod\n"
    "    code = tr_mod.editing_language(p, current_language())\n"
    "    return tr_mod.translate(p, code, text) if code else text\n"
    "\n"
    "\n"
    "def branches(c, p=None):\n"
)

EDITS = [
    ("def branches(c):\n", HELPER, 1),
    ("_('ВАРИАНТ {0}: {1}').format(str(i + 1), o['label'])",
     "_('ВАРИАНТ {0}: {1}').format(str(i + 1), _shown(p, o['label']))", 1),
    ("in branches(c):", "in branches(c, p):", 1),
]

path = ROOT / REL
raw = path.read_bytes().decode('utf-8')
text = raw.replace('\r\n', '\n')
if 'def _shown(' in text:
    print('Уже применено.')
    sys.exit(0)
for old, new, count in EDITS:
    if text.count(old) != count:
        print('Не нашёл нужное место, ничего не менял:')
        print(old[:90])
        sys.exit(1)

backup = ROOT / ('_backup_patch%d' % N)
backup.mkdir(exist_ok=True)
shutil.copy2(str(path), str(backup / 'command_view_model.py'))
for old, new, count in EDITS:
    text = text.replace(old, new)
if '\r\n' in raw:
    text = text.replace('\n', '\r\n')
path.write_bytes(text.encode('utf-8'))
print('Готово: заголовки вариантов в списке команд на языке интерфейса.')