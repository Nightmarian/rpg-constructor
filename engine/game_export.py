import copy
import hashlib
import json
import os
import re
import shutil
import sys
import time
import uuid
from pathlib import Path

from engine import exe_icon

FORMAT = 1
IMAGES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'}
SOUNDS = {'.mp3', '.ogg', '.wav', '.m4a', '.flac', '.aac', '.wma', '.opus'}
VIDEOS = {'.mp4', '.avi', '.mkv', '.webm', '.mov', '.wmv', '.m4v'}
FONTS = {'.ttf', '.otf'}
MEDIA = IMAGES | SOUNDS | VIDEOS | FONTS
PREFIX = 'assets/'


def safe_name(text, default='Game'):
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(text or '')).strip(' .')
    return cleaned[:60] or default


def asset_name(path):
    digest = hashlib.sha1(str(path).lower().encode('utf-8')).hexdigest()[:8]
    stem = re.sub(r'[^\w\-. ]+', '_', path.stem, flags=re.UNICODE).strip(' ._')[:40] or 'file'
    return digest + '_' + stem + path.suffix.lower()


def walk(node, visit):
    """Обходит словари и списки, заменяя строки на месте, если visit вернул не None."""
    if isinstance(node, dict):
        items = list(node.items())
    elif isinstance(node, list):
        items = list(enumerate(node))
    else:
        return
    for key, value in items:
        if isinstance(value, str):
            new = visit(value)
            if new is not None:
                node[key] = new
        else:
            walk(value, visit)


def looks_like_path(value):
    return len(value) < 400 and '\n' not in value and os.path.splitext(value)[1].lower() in MEDIA and ('/' in value or '\\' in value or ':' in value)


def find_source(value, bases):
    if not looks_like_path(value):
        return None
    path = Path(value)
    options = [path] if path.is_absolute() else [Path(base) / path for base in bases if base]
    for option in options:
        try:
            if option.is_file():
                return option.resolve()
        except OSError:
            pass
    return None


def plan(project, bases):
    """Копия проекта с путями вида assets/<имя>, список файлов для копирования и ненайденные пути."""
    data = copy.deepcopy(project)
    files = {}
    missing = []

    def visit(value):
        source = find_source(value, bases)
        if source is None:
            if looks_like_path(value) and value not in missing:
                missing.append(value)
            return None
        if source not in files:
            files[source] = PREFIX + asset_name(source)
        return files[source]
    walk(data, visit)
    size = 0
    for source in files:
        try:
            size += source.stat().st_size
        except OSError:
            pass
    videos = any(source.suffix.lower() in VIDEOS for source in files)
    return dict(data=data, files=files, missing=missing, size=size, videos=videos)


def vlc_candidates():
    return [
        Path(os.environ.get('PROGRAMFILES', 'C:\\Program Files')) / 'VideoLAN' / 'VLC',
        Path(os.environ.get('PROGRAMFILES(X86)', 'C:\\Program Files (x86)')) / 'VideoLAN' / 'VLC',
        Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'VideoLAN' / 'VLC',
        Path(os.environ.get('PROGRAMFILES', 'C:\\Program Files')) / 'VLC',
    ]


def find_vlc():
    for folder in vlc_candidates():
        try:
            if folder.is_dir() and (folder / 'libvlc.dll').is_file():
                return folder
        except OSError:
            pass
    return None


PLAYER_NAME = 'RPG-Player.exe'


def find_player():
    """Лёгкий плеер RPG-Player.exe рядом с редактором, в папке player или в dist проекта."""
    override = os.environ.get('RPGC_PLAYER')
    if override and os.path.isfile(override):
        return Path(override)
    folders = []
    if getattr(sys, 'frozen', False):
        here = Path(sys.executable).resolve().parent
        folders += [here, here / 'player']
    else:
        root = Path(__file__).resolve().parent.parent
        folders += [root / 'dist', root, root / 'build_win7' / 'dist']
    for folder in folders:
        candidate = folder / PLAYER_NAME
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            pass
    return None


def count_files(folder):
    return sum(len(names) for _, _, names in os.walk(str(folder)))


def export_game(project, out_parent, title, project_dir=None, resources_root=None, include_vlc=False, loader=None, progress=None, log=None, start_fullscreen=False, editor_version='', player=None, icon=None):
    def report(done, total, text):
        if progress is not None:
            progress(done, total, text)

    def note(text):
        if log is not None:
            log.info(text)

    name = safe_name(title)
    folder = Path(out_parent) / name
    game = folder / 'game'
    bases = [project_dir, resources_root]
    result = plan(project, bases)
    vlc = find_vlc() if include_vlc and result['videos'] else None
    vlc_total = count_files(vlc) if vlc else 0
    total = len(result['files']) + vlc_total + 3
    done = 0
    report(done, total, 'Подготовка…')
    if game.exists():
        shutil.rmtree(str(game))
    (game / 'assets').mkdir(parents=True, exist_ok=True)
    icon_ico = None
    icon_png = False
    icon_exe = False
    icon_error = ''
    if icon:
        try:
            icon_ico = exe_icon.make_ico(icon)
            exe_icon.make_png(icon, game / 'icon.png')
            icon_png = True
        except Exception as exc:
            icon_error = str(exc)
            note('Icon error: %s' % exc)
    for source, relative in result['files'].items():
        shutil.copy2(str(source), str(game / relative))
        done += 1
        report(done, total, source.name)
    game_id = project.get('game_id') or uuid.uuid4().hex
    data = result['data']
    data['game_id'] = game_id
    (game / 'project.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    meta = dict(format=FORMAT, title=str(title), game_id=game_id, exported=time.strftime('%Y-%m-%d %H:%M:%S'), editor=editor_version, fullscreen=bool(start_fullscreen), videos=bool(result['videos']), icon=icon_png)
    (game / 'game.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    done += 1
    report(done, total, 'Проверка проекта…')
    for relative in result['files'].values():
        if not (game / relative).is_file():
            raise RuntimeError('Не скопирован файл ' + relative)
    if loader is not None:
        loader(game / 'project.json')
    done += 1
    exe = None
    light = False
    source_exe = Path(player) if player else find_player()
    if source_exe is not None:
        light = True
    elif getattr(sys, 'frozen', False):
        source_exe = Path(sys.executable)
    if source_exe is not None:
        report(done, total, 'Копирую программу…')
        exe = folder / (name + '.exe')
        shutil.copy2(str(source_exe), str(exe))
        if icon_ico is not None:
            icon_exe = exe_icon.set_exe_icon(exe, icon_ico, log=log)
    else:
        main_file = Path(__file__).resolve().parent.parent / 'main.py'
        launcher = folder / 'Запустить (тест).bat'
        launcher.write_text('@echo off\r\nchcp 65001 >nul\r\ncd /d "%~dp0"\r\n"' + sys.executable + '" "' + str(main_file) + '" --game "%~dp0game"\r\npause\r\n', encoding='utf-8')
    done += 1
    vlc_state = 'нет видео'
    if result['videos']:
        vlc_state = 'не включён'
        if include_vlc:
            if vlc is None:
                vlc_state = 'VLC не найден'
            else:
                target = folder / 'vlc'
                if target.exists():
                    shutil.rmtree(str(target))

                def copier(src, dst):
                    nonlocal done
                    shutil.copy2(src, dst)
                    done += 1
                    if done % 20 == 0:
                        report(done, total, 'VLC…')
                shutil.copytree(str(vlc), str(target), copy_function=copier)
                vlc_state = 'включён'
    report(total, total, 'Готово')
    note('Game exported: %s files=%d size=%d vlc=%s exe=%s' % (folder, len(result['files']), result['size'], vlc_state, bool(exe)))
    return dict(folder=folder, exe=exe, light=light, files=len(result['files']), size=result['size'], missing=result['missing'], videos=result['videos'], vlc=vlc_state, game_id=game_id, icon_window=icon_png, icon_exe=icon_exe, icon_error=icon_error)
