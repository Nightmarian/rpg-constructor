import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

SLOTS = 30
PLAYER = {}


def base_folder(root):
    if getattr(sys, 'frozen', False):
        return Path(os.environ.get('APPDATA') or Path.home()) / 'RPG-Constructor'
    return Path(root)


class Saves:

    def __init__(self, root, project_path=None):
        if PLAYER.get('folder'):
            self.folder = Path(PLAYER['folder'])
            return
        name = Path(str(project_path)).stem if project_path else 'project'
        safe = re.sub(r'[^\w\-]+', '_', name, flags=re.UNICODE).strip('_') or 'project'
        try:
            digest = hashlib.md5(str(Path(str(project_path)).resolve()).encode('utf-8')).hexdigest()[:6] if project_path else 'local'
        except Exception:
            digest = 'local'
        self.folder = base_folder(root) / 'saves' / (safe + '_' + digest)

    def path(self, number):
        return self.folder / ('slot_%d.json' % number)

    def thumb_path(self, number):
        return self.folder / ('slot_%d.png' % number)

    def delete(self, number):
        for target in (self.path(number), self.thumb_path(number)):
            try:
                target.unlink()
            except FileNotFoundError:
                pass

    def read(self, number):
        try:
            data = json.loads(self.path(number).read_text(encoding='utf-8'))
            if isinstance(data, dict) and isinstance(data.get('state'), dict):
                return data
        except Exception:
            pass
        return None

    def infos(self):
        return [self.read(n) for n in range(1, SLOTS + 1)]

    def any(self):
        return any(self.read(n) for n in range(1, SLOTS + 1))

    def latest(self):
        best = None
        for n in range(1, SLOTS + 1):
            data = self.read(n)
            if data and (best is None or data.get('time', 0) >= best[0]):
                best = (data.get('time', 0), n)
        return best[1] if best else None

    def settings(self):
        try:
            loaded = json.loads((self.folder / 'settings.json').read_text(encoding='utf-8'))
            if isinstance(loaded, dict):
                return loaded
        except Exception:
            pass
        return {}

    def save_settings(self, data):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / 'settings.json').write_text(json.dumps(data), encoding='utf-8')
        except Exception:
            pass

    def write(self, number, state, where='', thumb=None):
        self.folder.mkdir(parents=True, exist_ok=True)
        try:
            if thumb is not None:
                thumb.save(self.thumb_path(number), 'PNG')
            elif self.thumb_path(number).exists():
                self.thumb_path(number).unlink()
        except Exception:
            pass
        data = dict(version=1, time=time.time(), where=where, state=state)
        target = self.path(number)
        temp = target.with_suffix('.tmp')
        temp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        os.replace(temp, target)
