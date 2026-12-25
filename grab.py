import ast
import sys

path = sys.argv[1]
names = sys.argv[2:]
src = open(path, encoding='utf-8').read()
lines = src.splitlines()
tree = ast.parse(src)

def walk(nodes, prefix=''):
    for n in nodes:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            yield prefix + n.name, n
            if isinstance(n, ast.ClassDef):
                yield from walk(n.body, prefix + n.name + '.')

found = list(walk(tree.body))
if not names:
    for full, n in found:
        print(f'{full}  ({n.end_lineno - n.lineno + 1} строк)')
else:
    out = []
    for full, n in found:
        if full in names or full.split('.')[-1] in names:
            out.append('# ' + path + ' :: ' + full)
            out.extend(lines[n.lineno - 1:n.end_lineno])
            out.append('')
    open('part.txt', 'w', encoding='utf-8').write('\n'.join(out))
    print('Записано в part.txt:', len(out), 'строк')