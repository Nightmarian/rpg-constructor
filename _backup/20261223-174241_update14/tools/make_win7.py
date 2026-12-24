import ast
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_py38 import check_file, walk

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'build_win7'
IGNORE = shutil.ignore_patterns('.git', '__pycache__', 'build', 'dist', 'build_win7', 'logs', 'recordings', '.venv', 'venv', '*.pyc')
REQUIREMENTS = 'Pillow<=10.4.0\nimageio\nimageio-ffmpeg\npython-vlc\nkeyboard\npygame-ce<2.5.3\nminiaudio\nnumpy\n'


def add_future(path, source):
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    index = 0
    if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(getattr(tree.body[0], 'value', None), ast.Constant) and isinstance(tree.body[0].value.value, str):
        index = tree.body[0].end_lineno
    lines.insert(index, 'from __future__ import annotations\n')
    path.write_text(''.join(lines), encoding='utf-8')


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT, OUT, ignore=IGNORE)
    (OUT / 'requirements.txt').write_text(REQUIREMENTS, encoding='utf-8')
    fixed = 0
    left = []
    for path in walk(OUT):
        issues, source = check_file(path)
        if issues and all(kind == 'annotation' for _, kind, _ in issues):
            add_future(path, source)
            fixed += 1
            issues, _ = check_file(path)
        for line, kind, text in issues:
            left.append(str(path.relative_to(OUT)) + ':' + str(line) + ': ' + text)
    print('Копия для Windows 7: ' + str(OUT))
    print('Файлов исправлено автоматически: ' + str(fixed))
    if left:
        print('Нужно исправить вручную в основном проекте:')
        for item in left:
            print('  ' + item)
        return 1
    print('Несовместимых мест не найдено.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
