# -*- coding: utf-8 -*-
"""Собирает исходники проекта в несколько текстовых файлов для передачи ассистенту.
Ничего не меняет в проекте. Результат: папка _share рядом со скриптом."""
import os
import subprocess
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / '_share'
TEXT = {'.py', '.md', '.txt', '.bat', '.json', '.toml', '.cfg', '.ini', '.spec', '.yml', '.yaml'}
SKIP_DIRS = {'.git', '_backup', '_share', '__pycache__', 'build', 'dist', '.venv', 'venv', 'node_modules', 'assets', 'releases', 'logs'}
LIMIT_FILE = 400_000

PACKS = [
    ('menu', 'Меню игры, инвентарь (вид и управление), настройки, горячие клавиши',
     ['engine/menu.py', 'engine/menu_view.py', 'engine/gpu_window.py', 'engine/bindings.py', 'engine/saves.py', 'project/menu_config.py', 'editor/menu_ui.py']),
    ('menu_editor', 'Редактор меню (экраны, перетаскивание, цвета, шрифты)',
     ['editor/menu_ui.py', 'project/menu_config.py', 'engine/menu_view.py', 'engine/menu.py']),
    ('items', 'Предметы: команды, условия, редактор предметов, использование',
     ['engine/world.py', 'project/schema.py', 'project/items_validation.py', 'project/storage.py', 'editor/items_ui.py', 'editor/command_ui.py', 'editor/conditions.py', 'editor/command_view_model.py', 'editor/menus.py', 'engine/menu.py', 'engine/menu_view.py']),
    ('events', 'Команды событий, диалоги, условия, выбор, переменные',
     ['engine/world.py', 'project/schema.py', 'editor/command_ui.py', 'editor/command_tree.py', 'editor/command_view_model.py', 'editor/conditions.py', 'engine/text.py', 'engine/dialogue_style.py']),
    ('game_window', 'Окно игры: отрисовка, ввод, видео, FPS, полный экран',
     ['engine/gpu_window.py', 'engine/scene.py', 'engine/world.py', 'engine/bindings.py', 'engine/videoplayer.py', 'engine/game_window.py']),
    ('music_sound', 'Фоновая музыка, звуки, громкость',
     ['engine/music.py', 'engine/audio.py', 'engine/menu.py', 'engine/gpu_window.py']),
    ('project_files', 'Формат проекта, сохранение и загрузка, проверка данных',
     ['project/*.py']),
    ('export', 'Экспорт готовой игры, плеер, сборка exe, Win7',
     ['**/*export*.py', 'main.py', 'build*.bat', '*.spec', 'install.bat', 'player*.py']),
    ('guide', 'Мини-гайд (демо-проект) и его тесты',
     ['tools/make_guide.py', 'tests/test_guide_project.py', 'tests/test_items.py']),
    ('tests', 'Все тесты проекта',
     ['tests/*.py']),
]

CHUNK = 220_000


def git(*args):
    try:
        run = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20)
        return run.stdout.strip() if run.returncode == 0 else ''
    except Exception:
        return ''


def files():
    listed = git('ls-files')
    names = [n for n in listed.splitlines() if n] if listed else []
    if not names:
        for folder, dirs, found in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in found:
                names.append(str((Path(folder) / name).relative_to(ROOT)).replace('\\', '/'))
    result = []
    for name in sorted(names):
        path = ROOT / name
        parts = Path(name).parts
        if any(p in SKIP_DIRS for p in parts[:-1]) or path.suffix.lower() not in TEXT or not path.is_file():
            continue
        if path.stat().st_size > LIMIT_FILE:
            continue
        result.append(name)
    return result


def main():
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob('*.txt'):
        old.unlink()
    names = files()
    groups = {}
    for name in names:
        top = Path(name).parts[0] if len(Path(name).parts) > 1 else 'root'
        groups.setdefault(top, []).append(name)
    index = ['Снимок проекта: ' + time.strftime('%d.%m.%Y %H:%M:%S'), '']
    index.append('Последние коммиты:\n' + (git('log', '-15', '--date=format:%d.%m.%Y %H:%M', '--pretty=%h %ad %s') or '(git недоступен)'))
    index.append('\nИзменено, но не закоммичено:\n' + (git('status', '--short') or '(нет или git недоступен)'))
    index.append('\nФайлы:')
    written = 0
    for top, members in sorted(groups.items()):
        part, size, number = [], 0, 1

        def flush():
            nonlocal part, size, number
            if part:
                target = OUT / ('%s_%d.txt' % (top, number))
                target.write_text(''.join(part), encoding='utf-8')
                index.append('  -> ' + target.name)
                number += 1
                part, size = [], 0
        for name in members:
            try:
                text = (ROOT / name).read_text(encoding='utf-8', errors='replace')
            except Exception:
                continue
            block = '\n===== FILE: %s (%d байт) =====\n%s\n' % (name, len(text.encode('utf-8')), text)
            if size and size + len(block) > CHUNK:
                flush()
            part.append(block)
            size += len(block)
            index.append('  %s' % name)
            written += 1
        flush()

    index.append('\n\nПАКЕТЫ ПО ЗАДАЧАМ (прикрепляй один файл pack_*.txt под свою задачу):')
    for key, title, patterns in PACKS:
        chosen = []
        for pattern in patterns:
            for path in sorted(ROOT.glob(pattern)):
                rel = str(path.relative_to(ROOT)).replace('\\', '/')
                if path.is_file() and rel in names and rel not in chosen:
                    chosen.append(rel)
        if not chosen:
            continue
        body = ''
        for rel in chosen:
            text = (ROOT / rel).read_text(encoding='utf-8', errors='replace')
            body += '\n===== FILE: %s (%d байт) =====\n%s\n' % (rel, len(text.encode('utf-8')), text)
        target = OUT / ('pack_%s.txt' % key)
        target.write_text(body, encoding='utf-8')
        index.append('\n%s — %s' % (target.name, title))
        index.append('  Внутри: ' + ', '.join(chosen))
        missing = [p for p in patterns if '*' not in p and not (ROOT / p).is_file()]
        if missing:
            index.append('  (нет в проекте: ' + ', '.join(missing) + ')')
    (OUT / '00_index.txt').write_text('\n'.join(index), encoding='utf-8')

    skill = [
        '---',
        'name: rpg-constructor-source',
        'description: "Исходный код проекта rpg-constructor, конструктор RPG на Python с движком, редактором, меню, предметами и экспортом. Используй, когда пользователь просит изменить, исправить или объяснить код этого проекта."',
        '---',
        '',
        '# Исходники rpg-constructor',
        '',
        'Снимок кода от ' + time.strftime('%d.%m.%Y %H:%M') + '. Файлы лежат в папке references/. Перед правкой открой нужный пакет и опирайся на точный текст файлов.',
        '',
        'Пакеты:',
    ]
    for key, title, patterns in PACKS:
        if (OUT / ('pack_%s.txt' % key)).exists():
            skill.append('- references/pack_%s.txt: %s' % (key, title))
    skill.append('')
    skill.append('Полный снимок по папкам: references/engine_*.txt, editor_*.txt, project_*.txt и др. Оглавление и коммиты: references/00_index.txt.')
    archive = OUT / 'rpg-constructor-source.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('SKILL.md', '\n'.join(skill) + '\n')
        for extra in sorted(OUT.glob('*.txt')):
            z.write(extra, 'references/' + extra.name)
    size = archive.stat().st_size / 1024 / 1024
    print('Навык для загрузки: %s (%.1f МБ, лимит 10 МБ)' % (archive, size))
    print('Готово: %d файлов собрано в папку %s' % (written, OUT))
    print('Прикрепи к чату 00_index.txt и один pack_*.txt под свою задачу (список — внутри индекса).')


if __name__ == '__main__':
    main()
