import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
target = ROOT / 'engine' / 'player_app.py'
text = target.read_text(encoding='utf-8')
marker = "        log.info('Язык игры: %s', self.world.language)\n"
probe = ("        log.info('tr-тест: %s | %s | %s', self.world.language, "
         "list((self.world.project.get('translations') or {}).keys()), self.world.tr('Да'))\n")

if 'tr-тест' in text:
    print('Уже применено.')
    sys.exit(0)
if text.count(marker) != 1:
    print('Не нашёл строку «Язык игры» ровно один раз, ничего не менял.')
    sys.exit(1)

shutil.copy2(str(target), str(target) + '.before_80')
target.write_text(text.replace(marker, marker + probe), encoding='utf-8')
print('Готово. Запусти exports\\комната\\Запустить (тест).bat и пришли строку «tr-тест» из консоли.')