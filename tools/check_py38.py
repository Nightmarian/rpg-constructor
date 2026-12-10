import ast
import io
import sys
import tokenize
from pathlib import Path

SKIP = {'.git', '__pycache__', 'build', 'dist', 'build_win7', 'logs', 'recordings', 'projects', '.venv', 'venv', 'assets'}
GENERIC = {'list', 'dict', 'tuple', 'set', 'frozenset', 'type'}
METHODS = {'removeprefix': 'str.removeprefix есть только в Python 3.9+', 'removesuffix': 'str.removesuffix есть только в Python 3.9+', 'bit_count': 'int.bit_count есть только в Python 3.10+'}
MODULES = {'zoneinfo': 3.9, 'graphlib': 3.9, 'tomllib': 3.11}


def walk(root):
    for path in sorted(Path(root).rglob('*.py')):
        if not (set(path.relative_to(root).parts[:-1]) & SKIP):
            yield path


def annotation_nodes(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.arg) and node.annotation is not None:
            yield node.annotation
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is not None:
            yield node.returns
        elif isinstance(node, ast.AnnAssign):
            yield node.annotation


def has_future(tree):
    return any(isinstance(n, ast.ImportFrom) and n.module == '__future__' and any(a.name == 'annotations' for a in n.names) for n in tree.body)


def check_tree(tree):
    issues = []
    future = has_future(tree)
    if not future:
        for root in annotation_nodes(tree):
            for node in ast.walk(root):
                if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
                    issues.append((node.lineno, 'annotation', 'Запись X | Y в аннотации работает только в Python 3.10+'))
                elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id in GENERIC:
                    issues.append((node.lineno, 'annotation', node.value.id + '[...] в аннотации работает только в Python 3.9+'))
    for node in ast.walk(tree):
        if isinstance(node, ast.Match):
            issues.append((node.lineno, 'code', 'Оператор match есть только в Python 3.10+'))
        elif isinstance(node, ast.Attribute) and node.attr in METHODS:
            issues.append((node.lineno, 'code', METHODS[node.attr]))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'zip' and any(k.arg == 'strict' for k in node.keywords):
            issues.append((node.lineno, 'code', 'zip(strict=...) есть только в Python 3.10+'))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr) and (isinstance(node.left, ast.Dict) or isinstance(node.right, ast.Dict)):
            issues.append((node.lineno, 'code', 'Объединение словарей через | есть только в Python 3.9+'))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split('.')[0] in MODULES:
                    issues.append((node.lineno, 'code', 'Модуль ' + alias.name + ' есть только в новых Python'))
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module.split('.')[0] in MODULES:
                issues.append((node.lineno, 'code', 'Модуль ' + node.module + ' есть только в новых Python'))
            if node.module == 'functools' and any(a.name == 'cache' for a in node.names):
                issues.append((node.lineno, 'code', 'functools.cache есть только в Python 3.9+, используйте lru_cache(maxsize=None)'))
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == 'functools' and node.attr == 'cache':
            issues.append((node.lineno, 'code', 'functools.cache есть только в Python 3.9+'))
    return issues


def check_fstrings(source):
    issues = []
    if sys.version_info < (3, 12):
        return issues
    stack = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            name = tokenize.tok_name.get(token.type, '')
            if name == 'FSTRING_START':
                quote = token.string.lstrip('rRfFbBuU')
                if stack and stack[-1] == quote[0]:
                    issues.append((token.start[0], 'code', 'Вложенная f-строка с теми же кавычками работает только в Python 3.12+'))
                stack.append(quote[0] if len(quote) == 1 else quote)
            elif name == 'FSTRING_END':
                if stack:
                    stack.pop()
            elif stack and name == 'STRING':
                text = token.string.lstrip('rRfFbBuU')
                if text and text[0] == stack[-1][0] and len(stack[-1]) == 1:
                    issues.append((token.start[0], 'code', 'Строка с теми же кавычками внутри f-строки работает только в Python 3.12+'))
            elif stack and name == 'COMMENT':
                issues.append((token.start[0], 'code', 'Комментарий внутри f-строки работает только в Python 3.12+'))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return issues


def check_file(path):
    source = Path(path).read_text(encoding='utf-8-sig')
    try:
        tree = ast.parse(source, filename=str(path), feature_version=(3, 8))
    except SyntaxError as exc:
        return [(exc.lineno or 0, 'code', 'Синтаксис не поддерживается в Python 3.8: ' + str(exc.msg))], source
    return sorted(set(check_tree(tree) + check_fstrings(source))), source


def main(root):
    total = 0
    for path in walk(root):
        issues, _ = check_file(path)
        for line, kind, text in issues:
            total += 1
            print(str(path.relative_to(root)) + ':' + str(line) + ': ' + text)
    print('Проблем для Python 3.8: ' + str(total))
    return 1 if total else 0


if __name__ == '__main__':
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    sys.exit(main(base))
