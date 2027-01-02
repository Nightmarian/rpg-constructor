# PROJECT_NOTES

## Общее
- Репозиторий Nightmarian/rpg-constructor, push идёт в ветку rpg-constructor-1.0 (меню-батник).
- Основной проект: Python 3.12 (build_win7.bat запускает конвертер через py -3.12). Версия для Windows 7 - генерируемая копия под Python 3.8, поэтому новый код должен быть совместим с 3.8 (проверка: tools/check_py38.py). Общение по-русски.
- Изменения делаются патчами apply_patch_N.py в корне; бэкапы в _backup_patchN. Блок запроса ask.py - до 12 строк.
- Патчи пишутся без запуска; результат подтверждает пользователь.

## Пути и данные
- main.py: ROOT. В Python-версии это папка исходников.
- В exe (патч 96): при первом запуске и при смене APP_VERSION assets распаковываются рядом с exe (маркер assets/.bundle_version), ROOT = папка exe.
- Рядом с exe лежат: assets/, projects/, recordings/, logs/, editor_settings.json.
- a.root используется и для ресурсов (assets, locales), и для пользовательских данных.

## Сборка
- Меню: батник с пунктами 1-8 (отчёт, push, откат, exe, запуск, ask, exe для Win7).
- build_exe.bat: .venv (или системный python), pip install --upgrade pyinstaller keyboard pygame-ce, затем PyInstaller --onefile --windowed --name RPG-Constructor, icon icon\icon.ico, add-data assets, project, icon; collect-all recap, imageio_ffmpeg, keyboard, pygame. Результат: dist\RPG-Constructor.exe. Те же параметры есть в RPG-Constructor.spec.
- build_win7.bat: py -3.12 tools\make_win7.py создаёт build_win7/, затем в ней venv на py -3.8, requirements.txt, miniaudio==1.51 (необязательно), pyinstaller; собираются RPG-Constructor.spec и RPG-Player.spec (onefile). Результат: build_win7\dist. Исправления делать только в основном проекте.
- Перед релизом проверять именно exe в чистой папке: запуск, язык, сохранение, новый проект, экспорт.

## Журнал патчей
- 88: сохранение dirty-проекта при выходе (результат не подтверждён).
- 89: Ctrl+C/V по keycode, editor/keyboard.py (результат не подтверждён).
- 92-94: перезапуск после смены языка; 94 отключал его в exe.
- 95: ROOT от папки exe (заменён патчем 96).
- 96: распаковка assets рядом с exe, язык работает (подтверждено).
- 97: автоперезапуск в exe включён снова.
- 98: команда MAP в ask.py, этот файл.
- 99: ask.py не индексирует build_win7 и apply_patch_N.py, тесты в MAP сжаты.
- 100: FULL читает не только .py; раздел Структура.
- 101: заметки уточнены (версии Python, сборки, архитектура из старого handoff).

## Открытые задачи
- Новый проект должен спрашивать язык оригинала и писать main_language (translations_ui: origin_choices, change_main, ensure_main; нужны project/map_tools.py и project/translations.py).
- Проверить на Windows 7: перезапуск после смены языка, Ctrl+C/V на русской раскладке.

## Структура
- build_win7/ создаётся tools/make_win7.py (копия проекта с совместимостью под Python 3.8, проверка - tools/check_py38.py). Руками не править; ask.py её не индексирует.
- editor/: редактор на Tk (app.py - главное окно, menus.py - меню и язык, *_ui.py - окна, translations_ui.py - переводы).
- engine/: игра и рантайм (world.py - логика, scene.py - отрисовка, gpu_window.py - окно, menu.py - игровое меню, language.py - языки).
- project/: схема, проверки, storage, translations, migrate. support/: i18n, crashlog, dpi, po_import. screen_recorder/: запись экрана.
- tools/: ask.py, i18n_*, make_guide, make_ambient, make_win7, check_py38. tests/: unittest (в ask.py: TEST:).
- Данные: assets/ (demo_project.json, guide_project.json, profiles.json), locales/ (en.po, uk.po), projects/, saves/.
- Документы в корне: AI_HANDOFF_RU.md, PROJECT_MAP.md, KNOWN_ISSUES.md, CHANGELOG.md (старые, могут быть неактуальны).
- Команды ask.py: ASK, GREP, OUTLINE, FULL (в т.ч. .bat/.md/.json), LINES, TREE, MAP, TEST.

## Архитектура (из AI_HANDOFF_RU.md для 0.9, перепроверять по коду)
- Схема проекта 7; миграция v6->7 без потери страниц. Открытие старого формата создаёт новый файл *_090_timestamp.json, не перезаписывая исходный.
- Ресурсы проекта - ссылки на файлы, а не портативный bundle.
- World.view_state только читает, snapshot копирует. NPCs.sync кешируется; при ручном редактировании вызывать invalidate (App.invalidate делает это).
- Столкновения: engine/passage.allowed. Клетка blocked; edges=[x,y,direction] запрещают ВЫХОД; стена = парные направленные рёбра. Направления: 0 вниз, 1 влево, 2 вправо, 3 вверх.
- Fade: коммит карты строго в чёрном. Тесты мгновенной передачи используют transition_seconds=0; отдельные fade-тесты не удалять.
- Параметры ресурса scale/anchor общие для всех ссылок. comment/separator - пустые команды.
- main.py только запуск; модули небольшие.
- Исторические документы в корне (могут быть неактуальны): AI_HANDOFF_RU.md, KNOWN_ISSUES.md, PROJECT_MAP.md, CHANGELOG.md, HOTFIX_*, README_080_REFERENCE.md.
