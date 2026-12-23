# -*- coding: utf-8 -*-
"""Обновление 6: громкость в децибелах, тишина только на нуле.
Запуск: python patch_update_6.py (из корня проекта, рядом с main.py).

Каждая правка проверяется отдельно. Если место правки не найдено, эта правка пропускается
и выводится сообщение; остальные применяются. Старые файлы сохраняются в _backup/.
"""
import os
import sys
import shutil
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP = os.path.join(ROOT, "_backup", datetime.now().strftime("%Y%m%d-%H%M%S") + "_update6")

NEW_FILES = {}

GROUPS = {'engine/menu.py': [{'name': 'громкость в децибелах: тишина только на нуле', 'marker': 'MASTER_RANGE_DB = 20', 'ops': [('exact', "def level(kind):\n    base = LEVELS['master'] * LEVELS.get(kind, 1.0)\n    if base <= 0:\n        return 0.0\n    return base ** VOLUME_CURVE\n", "MASTER_RANGE_DB = 20\nPART_RANGE_DB = 30\n\n\ndef db_gain(value, span):\n    value = max(0.0, min(1.0, value))\n    if value <= 0:\n        return 0.0\n    return 10 ** ((value - 1) * span / 20)\n\n\ndef level(kind):\n    return db_gain(LEVELS['master'], MASTER_RANGE_DB) * db_gain(LEVELS.get(kind, 1.0), PART_RANGE_DB)\n")]}], 'engine/video_player.py': [{'name': 'видео: громкость VLC не округляется до нуля (1/2)', 'marker': 'max(1, int(round(volume * 100)))', 'ops': [('exact', "            player.audio_set_volume(int(round(level('video') * 100)))\n", "            volume = level('video')\n            player.audio_set_volume(max(1, int(round(volume * 100))) if volume > 0 else 0)\n")]}, {'name': 'видео: громкость VLC не округляется до нуля (2/2)', 'marker': 'max(1, int(round(volume_now * 100)))', 'ops': [('exact', "        target = int(round(level('video') * 100))\n", "        volume_now = level('video')\n        target = max(1, int(round(volume_now * 100))) if volume_now > 0 else 0\n")]}]}


def find_one(lines, stripped):
    hits = [i for i, line in enumerate(lines) if line.strip() == stripped]
    return hits[0] if len(hits) == 1 else None


def indented(lines, base):
    return [(base + line) if line else "" for line in lines]


def apply_group(text, group):
    work = text
    for op in group["ops"]:
        kind = op[0]
        if kind == "exact":
            if work.count(op[1]) != 1:
                return None
            work = work.replace(op[1], op[2], 1)
            continue
        lines = work.split("\n")
        index = find_one(lines, op[1])
        if index is None:
            return None
        base = lines[index][: len(lines[index]) - len(lines[index].lstrip())]
        new = indented(op[2], base)
        if kind == "line_after":
            lines[index + 1:index + 1] = new
        elif kind == "line_before":
            lines[index:index] = new
        elif kind == "line_replace":
            lines[index:index + 1] = new
        work = "\n".join(lines)
    return work


def main():
    if not os.path.isfile(os.path.join(ROOT, "main.py")):
        print("Положи этот файл в корень проекта (рядом с main.py).")
        return 1
    os.makedirs(BACKUP, exist_ok=True)
    failed = 0
    for rel, groups in GROUPS.items():
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            print("  НЕТ ФАЙЛА    ", rel)
            failed += 1
            continue
        with open(path, encoding="utf-8", newline="") as f:
            raw = f.read()
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        changed = False
        for group in groups:
            if group["marker"] in text:
                print("  уже внесено  ", rel, "-", group["name"])
                continue
            result = apply_group(text, group)
            if result is None:
                print("  ПРОПУЩЕНО    ", rel, "-", group["name"], "(место правки не найдено)")
                failed += 1
                continue
            text = result
            changed = True
            print("  внесено      ", rel, "-", group["name"])
        if changed:
            dst = os.path.join(BACKUP, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "w", encoding="utf-8", newline="") as f:
                f.write(raw)
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text.replace("\n", "\r\n") if crlf else text)
    for rel, content in NEW_FILES.items():
        path = os.path.join(ROOT, rel)
        if os.path.isfile(path):
            dst = os.path.join(BACKUP, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(path, dst)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(content)
        print("  записан      ", rel)
    print("\nГотово. Копии прежних файлов: " + BACKUP)
    if failed:
        print("Пропущено правок: %d. Пришли ассистенту этот текст и файл, где не нашлось место." % failed)
    return 0


if __name__ == "__main__":
    code = main()
    sys.exit(code)
