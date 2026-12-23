# -*- coding: utf-8 -*-
"""Применяет обновление: копирует файлы из zip-архивов папки update/ в проект.

Положи этот файл в корень проекта (рядом с main.py), а присланный архив -
в папку update/. Затем запусти apply_update.bat (двойной клик).
Заменённые файлы сохраняются в _backup/<дата-время>/ с той же структурой папок.
"""
import os
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
UPDATE_DIR = os.path.join(ROOT, "update")
BACKUP_DIR = os.path.join(ROOT, "_backup", datetime.now().strftime("%Y%m%d-%H%M%S"))
APPLIED_DIR = os.path.join(UPDATE_DIR, "applied")
SKIP_PARTS = {"__pycache__", ".git", "_backup", "update", "build", "build_win7", "dist", ".venv", "venv", "node_modules", "site-packages"}
UNPLACED_DIR = os.path.join(UPDATE_DIR, "_unplaced")


def find_content_root(folder):
    """Если в архиве одна корневая папка (например rpg-constructor-1.2.3), заходим в неё."""
    items = [n for n in os.listdir(folder) if n != "__MACOSX"]
    if len(items) == 1:
        sub = os.path.join(folder, items[0])
        if os.path.isdir(sub) and items[0].lower().startswith("rpg-constructor"):
            return sub
    return folder


def index_project():
    """Имя файла -> список относительных путей в проекте."""
    idx = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_PARTS]
        for name in filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), ROOT)
            idx.setdefault(name.lower(), []).append(rel)
    return idx


def copy_in(src, rel):
    dst = os.path.join(ROOT, rel)
    if os.path.abspath(dst) == os.path.abspath(__file__):
        return None
    status = "создан  "
    if os.path.exists(dst):
        bak = os.path.join(BACKUP_DIR, rel)
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        shutil.copy2(dst, bak)
        status = "заменён"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    print(f"  {status}  {rel}")
    return status


def apply_folder(src_root):
    changed, created, unplaced = 0, 0, []
    idx = index_project()
    for dirpath, dirnames, filenames in os.walk(src_root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_PARTS]
        for name in filenames:
            if name.endswith((".pyc", ".pyo")) or name in ("Thumbs.db", ".DS_Store"):
                continue
            src = os.path.join(dirpath, name)
            rel = os.path.relpath(src, src_root)
            if os.path.dirname(rel) == "":
                matches = idx.get(name.lower(), [])
                if len(matches) == 1:
                    rel = matches[0]
                elif len(matches) > 1:
                    print(f"  ПРОПУЩЕН {name}: подходит несколько файлов: {', '.join(matches)}")
                    unplaced.append(src)
                    continue
                else:
                    print(f"  ПРОПУЩЕН {name}: в проекте нет файла с таким именем")
                    unplaced.append(src)
                    continue
            status = copy_in(src, rel)
            if status == "заменён":
                changed += 1
            elif status:
                created += 1
    if unplaced:
        os.makedirs(UNPLACED_DIR, exist_ok=True)
        for src in unplaced:
            shutil.copy2(src, os.path.join(UNPLACED_DIR, os.path.basename(src)))
    return changed, created, len(unplaced)


def main():
    os.makedirs(UPDATE_DIR, exist_ok=True)
    zips = sorted(
        (f for f in os.listdir(UPDATE_DIR) if f.lower().endswith(".zip")),
        key=lambda f: os.path.getmtime(os.path.join(UPDATE_DIR, f)),
    )
    loose = [n for n in os.listdir(UPDATE_DIR) if n not in ("applied", "_unplaced") and not n.lower().endswith(".zip")]
    if not zips and not loose:
        print("В папке update/ пусто. Положи туда присланный zip-архив или файлы.")
        return 1

    total_changed = total_created = total_unplaced = 0
    for z in zips:
        print(f"Архив: {z}")
        tmp = tempfile.mkdtemp(prefix="rpgc_upd_")
        try:
            with zipfile.ZipFile(os.path.join(UPDATE_DIR, z)) as zf:
                zf.extractall(tmp)
            c, n, u = apply_folder(find_content_root(tmp))
            total_changed += c
            total_created += n
            total_unplaced += u
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(APPLIED_DIR, exist_ok=True)
        shutil.move(os.path.join(UPDATE_DIR, z),
                    os.path.join(APPLIED_DIR, datetime.now().strftime("%Y%m%d-%H%M%S_") + z))

    if loose:
        print("Файлы из update/ (без архива):")
        tmp = tempfile.mkdtemp(prefix="rpgc_upd_")
        try:
            for n in loose:
                s = os.path.join(UPDATE_DIR, n)
                d = os.path.join(tmp, n)
                shutil.copytree(s, d) if os.path.isdir(s) else shutil.copy2(s, d)
            c, n, u = apply_folder(find_content_root(tmp))
            total_changed += c
            total_created += n
            total_unplaced += u
            for n in loose:
                s = os.path.join(UPDATE_DIR, n)
                shutil.rmtree(s) if os.path.isdir(s) else os.remove(s)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    print(f"\nГотово. Заменено: {total_changed}, создано: {total_created}.")
    if total_unplaced:
        print(f"НЕ размещено файлов: {total_unplaced}. Они лежат в update/_unplaced - скажи об этом ассистенту.")
    if total_changed:
        print(f"Старые версии сохранены в: {BACKUP_DIR}")
    return 0


if __name__ == "__main__":
    code = main()
    sys.exit(code)
