import ast
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
path = ROOT / 'editor' / 'command_ui.py'

source = path.read_bytes().decode('utf-8')
text = source.replace('\r\n', '\n')

edits = [
    (
        """    def field(row, key, text, value, choices=None):
        ttk.Label(body, text=text).grid(row=row, column=0, sticky='w', pady=6)
        var = tk.StringVar(value=str(value))
        values[key] = var
        widget = ttk.Combobox(body, textvariable=var, values=choices, state='readonly', width=44) if choices is not None else ttk.Entry(body, textvariable=var, width=44)
        widget.grid(row=row, column=1, pady=6, sticky='w')
        return widget
""",
        """    def field(row, key, text, value, choices=None):
        ttk.Label(body, text=text).grid(row=row, column=0, sticky='w', padx=(0, 16), pady=8)
        var = tk.StringVar(value=str(value))
        values[key] = var
        widget = ttk.Combobox(body, textvariable=var, values=choices, state='readonly', width=44) if choices is not None else ttk.Entry(body, textvariable=var, width=44)
        widget.grid(row=row, column=1, pady=8, sticky='w')
        return widget
""",
    ),
    (
        """    def file_field(row, key, text, value, patterns):
        ttk.Label(body, text=text).grid(row=row, column=0, sticky='w', pady=6)
        var = tk.StringVar(value=str(value))
        values[key] = var
        ttk.Entry(body, textvariable=var, width=44).grid(row=row, column=1, pady=6, sticky='w')
        def choose():
            name = filedialog.askopenfilename(parent=w, filetypes=patterns)
            if name:
                var.set(name)
        ttk.Button(body, text=_('Выбрать…'), command=choose).grid(row=row, column=2, padx=4)
""",
        """    def file_field(row, key, text, value, patterns):
        ttk.Label(body, text=text).grid(row=row, column=0, sticky='w', padx=(0, 16), pady=8)
        var = tk.StringVar(value=str(value))
        values[key] = var
        ttk.Entry(body, textvariable=var, width=44).grid(row=row, column=1, pady=8, sticky='w')
        def choose():
            name = filedialog.askopenfilename(parent=w, filetypes=patterns)
            if name:
                var.set(name)
        ttk.Button(body, text=_('Выбрать…'), command=choose).grid(row=row, column=2, padx=(12, 0), pady=8, sticky='w')
""",
    ),
]

changed = False
for old, new in edits:
    if text.count(old) == 1:
        text = text.replace(old, new, 1)
        changed = True
    elif text.count(new) == 1:
        continue
    else:
        print('Не найден однозначный фрагмент:', old.splitlines()[0].strip())
        print('Файл не изменён.')
        sys.exit(1)

if not changed:
    print('Отступы уже добавлены.')
    sys.exit(0)

try:
    ast.parse(text, filename=str(path))
except SyntaxError as exc:
    print('Ошибка синтаксиса. Файл не изменён:', exc)
    sys.exit(1)

backup = ROOT / '_backup_patch116'
backup.mkdir(exist_ok=True)
backup_file = backup / 'command_ui.py'
if backup_file.exists():
    print('Резервная копия уже существует. Файл не изменён:')
    print(backup_file)
    sys.exit(1)

shutil.copy2(str(path), str(backup_file))
if '\r\n' in source:
    text = text.replace('\n', '\r\n')
path.write_bytes(text.encode('utf-8'))
print('Готово: увеличены промежутки между подписями, полями и кнопками.')