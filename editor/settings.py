import copy
import hashlib
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import ImageFont
from project.schema import validate
from editor.modal import wait
from support.i18n import _

def show(a):
    w = tk.Toplevel(a.window)
    w.title(_('Камера, шрифт и качество'))
    values = {}
    font = [a.project.get('font', '')]
    fields = [('camera_zoom', _('Масштаб сцены'), a.project['camera_zoom']), ('speed', _('Скорость px/с'), a.project['speed']), ('animation_fps', _('Кадров анимации/с'), a.project['animation_fps']), ('font_size', _('Размер текста'), a.project['font_size']), ('width', _('Ширина MP4'), a.project['output_size'][0]), ('height', _('Высота MP4'), a.project['output_size'][1]), ('reach', _('Дотягивание героя до события, клеток (0,1–10)'), a.project.get('reach', 1))]
    for row, (key, text, value) in enumerate(fields):
        ttk.Label(w, text=text).grid(row=row, column=0, padx=12, pady=3, sticky='w')
        var = tk.StringVar(value=str(value))
        values[key] = var
        ttk.Entry(w, textvariable=var, width=18).grid(row=row, column=1, padx=12, pady=3)
    quality = tk.StringVar(value=a.project['preview'])
    ttk.Label(w, text=_('Предпросмотр')).grid(row=7, column=0, padx=12, pady=3, sticky='w')
    ttk.Combobox(w, textvariable=quality, values=['native', 'economy', '1080p'], state='readonly', width=16).grid(row=7, column=1, pady=3)

    def pick():
        path = filedialog.askopenfilename(parent=w, filetypes=[(_('Шрифты'), '*.ttf *.otf')])
        if path:
            try:
                ImageFont.truetype(path, 22)
                font[0] = path
                label.set(path)
            except Exception as exc:
                messagebox.showerror(_('Шрифт'), str(exc), parent=w)
    label = tk.StringVar(value=font[0] or 'DejaVuSans')
    ttk.Label(w, textvariable=label, wraplength=330, justify='left').grid(row=8, column=0, columnspan=2, padx=12, pady=(6, 4), sticky='w')
    ttk.Button(w, text=_('Выбрать шрифт…'), command=pick).grid(row=9, column=0)
    ttk.Button(w, text=_('Сбросить шрифт'), command=lambda: (font.__setitem__(0, ''), label.set('DejaVuSans'))).grid(row=9, column=1)

    def number(text):
        v = float(text.replace(',', '.'))
        return int(v) if v == int(v) else v

    def save():
        try:
            p = copy.deepcopy(a.project)
            for key in ('camera_zoom', 'speed', 'animation_fps'):
                p[key] = float(values[key].get().replace(',', '.'))
            p.update(font_size=int(values['font_size'].get()), output_size=[int(values['width'].get()), int(values['height'].get())], preview=quality.get(), reach=number(values['reach'].get()))
            validate(p)
            if font[0]:
                from pathlib import Path
                src = Path(font[0])
                dest = a.root / 'assets' / 'imported' / ('font_' + hashlib.sha256(src.read_bytes()).hexdigest()[:12] + src.suffix.lower())
                dest.parent.mkdir(exist_ok=True)
                if src.resolve() != dest.resolve():
                    shutil.copyfile(src, dest)
                p['font'] = str(dest.resolve())
            else:
                p['font'] = ''
            a.project.clear()
            a.project.update(p)
            a.dirty = True
            a.reload_scene()
            w.destroy()
        except Exception as exc:
            messagebox.showerror(_('Настройки'), str(exc), parent=w)
    ttk.Label(w, text=_('native — чётко по окну; economy — 960×540; 1080p — ограничение.\nРазмер видео: любой, если обе стороны чётные и от 180 до 3840, площадь не больше 3840×2160, а соотношение сторон от 2:5 до 12:5. Можно вертикальное и квадратное. 30 к/с, без звука.'), wraplength=330, justify='left').grid(row=10, column=0, columnspan=2, padx=12, pady=(4, 6), sticky='w')
    presets = {'16:9  1920×1080': (1920, 1080), _('9:16  1080×1920 (вертикальное, TikTok)'): (1080, 1920), _('1:1  1080×1080 (квадрат)'): (1080, 1080), '4:5  1080×1350': (1080, 1350), '4:3  1440×1080': (1440, 1080), '21:9  2560×1080': (2560, 1080)}
    chosen = tk.StringVar(value=_('Быстрый выбор размера…'))
    preset_box = ttk.Combobox(w, textvariable=chosen, values=list(presets), state='readonly', width=38)
    preset_box.grid(row=11, column=0, columnspan=2, padx=12, pady=(0, 6))

    def apply_preset(_event=None):
        size = presets.get(chosen.get())
        if size:
            values['width'].set(str(size[0]))
            values['height'].set(str(size[1]))
    preset_box.bind('<<ComboboxSelected>>', apply_preset)
    ttk.Button(w, text=_('Применить'), command=save).grid(row=12, column=0, pady=8)
    ttk.Button(w, text=_('Отмена'), command=w.destroy).grid(row=12, column=1, pady=8)
    wait(a, w)
