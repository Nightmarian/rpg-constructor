import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from PIL import Image
from editor.modal import wait
from editor.scroll_panel import fit_dialog
from editor import profile_tools as tools
from support.i18n import _

KINDS = {'character': _('Персонаж'), 'object': _('Объект')}

def manage(a):
    if a.playing or a.job:
        return
    p = a.project
    w = tk.Toplevel(a.window)
    w.title(_('Управление графикой'))
    fit_dialog(w, 820, 520)
    footer = ttk.Frame(w, padding=8)
    footer.pack(side='bottom', fill='x')
    body = ttk.Frame(w, padding=8)
    body.pack(fill='both', expand=True)
    ttk.Label(body, text=_('Графику, которая нигде не используется, можно удалить. Чтобы удалить неверного героя, сначала сделайте героем другой персонажа.'), wraplength=760, justify='left').pack(anchor='w', pady=4)
    holder = ttk.Frame(body)
    holder.pack(fill='both', expand=True)
    tree = ttk.Treeview(holder, columns=('kind', 'use'), show='tree headings', selectmode='browse', height=14)
    tree.heading('#0', text=_('Название'))
    tree.heading('kind', text=_('Тип'))
    tree.heading('use', text=_('Где используется'))
    tree.column('#0', width=260)
    tree.column('kind', width=100)
    tree.column('use', width=320)
    bar = ttk.Scrollbar(holder, orient='vertical', command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    tree.pack(side='left', fill='both', expand=True)
    bar.pack(side='left', fill='y')

    def selected():
        picked = tree.selection()
        return picked[0] if picked else None

    def refresh(choose=None):
        tree.delete(*tree.get_children())
        for key, spec in p['profiles'].items():
            text = tools.description(tools.usage(p, key)) or _('не используется')
            tree.insert('', 'end', iid=key, text=spec['name'], values=(KINDS.get(spec['kind'], spec['kind']), text))
        if choose in p['profiles']:
            tree.selection_set(choose)

    def need():
        key = selected()
        if key is None:
            messagebox.showinfo(_('Графика'), _('Сначала выберите графику в списке.'), parent=w)
        return key

    def rename():
        key = need()
        if key is None:
            return
        name = simpledialog.askstring(_('Переименовать'), _('Новое название:'), initialvalue=p['profiles'][key]['name'], parent=w)
        if name is None:
            return
        try:
            tools.rename(p, key, name)
        except ValueError as exc:
            messagebox.showerror(_('Переименовать'), str(exc), parent=w)
            return
        a.dirty = True
        refresh(key)

    def hero():
        key = need()
        if key is None:
            return
        try:
            tools.set_hero(p, key)
        except ValueError as exc:
            messagebox.showerror(_('Герой'), str(exc), parent=w)
            return
        a.dirty = True
        refresh(key)

    def resize():
        key = need()
        if key is None:
            return
        from editor.graphics_ui import edit
        edit(a, p, key)
        a.dirty = True

    def replace():
        key = need()
        if key is None:
            return
        spec = p['profiles'][key]
        source = filedialog.askopenfilename(parent=w, title=_('Новая картинка для «{0}»').format(spec['name']), filetypes=[(_('Изображения'), '*.png *.webp *.bmp'), (_('Все файлы'), '*.*')])
        if not source:
            return
        try:
            image = Image.open(source).convert('RGBA')
            fw, fh = spec['frame_size']
            need_w = max(spec['counts']) * fw
            need_h = len(spec['counts']) * fh
            if image.width < need_w or image.height < need_h:
                raise ValueError(_('Картинка {0}×{1} не подходит: нужно не меньше {2}×{3} (кадр {4}×{5}, строк {6}).').format(image.width, image.height, need_w, need_h, fw, fh, len(spec["counts"])))
            folder = a.root / 'assets' / 'imported'
            folder.mkdir(parents=True, exist_ok=True)
            dest = folder / (key + '.png')
            image.save(dest)
            spec['file'] = str(dest.resolve())
        except Exception as exc:
            a.log.exception('Replace graphic')
            messagebox.showerror(_('Обновить картинку'), str(exc), parent=w)
            return
        a.dirty = True
        messagebox.showinfo(_('Обновить картинку'), _('Картинка заменена. Размер кадра, число кадров и опора остались прежними.'), parent=w)

    def delete():
        key = need()
        if key is None:
            return
        try:
            tools.usage(p, key)
            u = tools.usage(p, key)
            if u['hero'] or u['pages'] or u['objects']:
                raise ValueError(_('Нельзя удалить, графика используется: {0}').format(tools.description(u)))
        except ValueError as exc:
            messagebox.showinfo(_('Удаление'), str(exc), parent=w)
            return
        if not messagebox.askyesno(_('Удаление'), _('Удалить «{0}» из проекта? Файл картинки на диске останется.').format(p['profiles'][key]['name']), parent=w):
            return
        tools.remove(p, key)
        a.dirty = True
        refresh()

    ttk.Button(footer, text=_('Закрыть'), command=w.destroy).pack(side='right', padx=6)
    ttk.Button(footer, text=_('Удалить'), command=delete).pack(side='right', padx=6)
    ttk.Button(footer, text=_('Обновить картинку…'), command=replace).pack(side='right', padx=6)
    ttk.Button(footer, text=_('Размер и опора…'), command=resize).pack(side='right', padx=6)
    ttk.Button(footer, text=_('Сделать героем'), command=hero).pack(side='right', padx=6)
    ttk.Button(footer, text=_('Переименовать'), command=rename).pack(side='right', padx=6)
    refresh(p['hero'])
    wait(a, w)
    a.reload_scene()
    if hasattr(a, 'object_box'):
        from editor.objects_ui import refresh_toolbar
        refresh_toolbar(a)
