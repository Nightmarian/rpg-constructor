import ctypes
import io
import os
import shutil
import struct

SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
RT_ICON = 3
RT_GROUP_ICON = 14
FIRST_ICON_ID = 200


def square(source):
    from PIL import Image
    image = Image.open(source)
    image.load()
    image = image.convert('RGBA')
    side = max(image.size)
    canvas = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    canvas.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
    if side != 256:
        canvas = canvas.resize((256, 256), Image.LANCZOS)
    return canvas


def make_ico(source):
    buffer = io.BytesIO()
    square(source).save(buffer, format='ICO', sizes=SIZES)
    return buffer.getvalue()


def make_png(source, target):
    square(source).save(str(target), format='PNG')


def split_ico(data):
    reserved, kind, count = struct.unpack_from('<HHH', data, 0)
    if kind != 1 or count < 1:
        raise ValueError('Это не ico')
    entries = []
    for index in range(count):
        width, height, colors, _, planes, bits, size, offset = struct.unpack_from('<BBBBHHII', data, 6 + index * 16)
        entries.append((width, height, colors, planes or 1, bits or 32, data[offset:offset + size]))
    return entries


def group_data(entries, first_id):
    out = struct.pack('<HHH', 0, 1, len(entries))
    for index, (width, height, colors, planes, bits, blob) in enumerate(entries):
        out += struct.pack('<BBBBHHIH', width, height, colors, 0, planes, bits, len(blob), first_id + index)
    return out


def pe_end(data):
    start = struct.unpack_from('<I', data, 0x3c)[0]
    if data[start:start + 4] != b'PE\0\0':
        raise ValueError('Не PE-файл')
    sections = struct.unpack_from('<H', data, start + 6)[0]
    optional = struct.unpack_from('<H', data, start + 20)[0]
    table = start + 24 + optional
    end = 0
    for index in range(sections):
        size, pointer = struct.unpack_from('<II', data, table + index * 40 + 16)
        end = max(end, pointer + size)
    return end


def existing_groups(path):
    from ctypes import wintypes
    kernel = ctypes.windll.kernel32
    kernel.LoadLibraryExW.restype = ctypes.c_void_p
    kernel.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_ulong]
    kernel.FreeLibrary.argtypes = [ctypes.c_void_p]
    kernel.EnumResourceNamesW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    kernel.EnumResourceLanguagesW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    names_type = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    langs_type = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ushort, ctypes.c_void_p)
    module = kernel.LoadLibraryExW(path, None, 0x2)
    found = []
    if not module:
        return found
    names = []

    def on_name(handle, kind, name, param):
        value = name or 0
        names.append(value if value < 65536 else ctypes.wstring_at(value))
        return True

    def on_lang(handle, kind, name, lang, param):
        found.append((current[0], lang))
        return True
    current = [None]
    callback_names = names_type(on_name)
    callback_langs = langs_type(on_lang)
    try:
        kernel.EnumResourceNamesW(module, ctypes.c_void_p(RT_GROUP_ICON), callback_names, None)
        for name in list(names):
            current[0] = name
            pointer = ctypes.c_void_p(name) if isinstance(name, int) else ctypes.cast(ctypes.c_wchar_p(name), ctypes.c_void_p)
            kernel.EnumResourceLanguagesW(module, ctypes.c_void_p(RT_GROUP_ICON), pointer, callback_langs, None)
    finally:
        kernel.FreeLibrary(module)
    return found


def _update(path, ico):
    kernel = ctypes.windll.kernel32
    kernel.BeginUpdateResourceW.restype = ctypes.c_void_p
    kernel.BeginUpdateResourceW.argtypes = [ctypes.c_wchar_p, ctypes.c_int]
    kernel.UpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ushort, ctypes.c_void_p, ctypes.c_ulong]
    kernel.EndUpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    entries = split_ico(ico)
    groups = existing_groups(path) or [(1, 1033)]
    handle = kernel.BeginUpdateResourceW(path, False)
    if not handle:
        return False
    keep = []
    ok = False
    try:
        lang = groups[0][1]
        for index, entry in enumerate(entries):
            blob = ctypes.create_string_buffer(entry[5], len(entry[5]))
            keep.append(blob)
            if not kernel.UpdateResourceW(handle, ctypes.c_void_p(RT_ICON), ctypes.c_void_p(FIRST_ICON_ID + index), lang, ctypes.addressof(blob), len(entry[5])):
                raise OSError('UpdateResource RT_ICON')
        raw = group_data(entries, FIRST_ICON_ID)
        for name, group_lang in groups:
            blob = ctypes.create_string_buffer(raw, len(raw))
            keep.append(blob)
            pointer = ctypes.c_void_p(name) if isinstance(name, int) else ctypes.cast(ctypes.c_wchar_p(name), ctypes.c_void_p)
            keep.append(pointer)
            if not kernel.UpdateResourceW(handle, ctypes.c_void_p(RT_GROUP_ICON), pointer, group_lang, ctypes.addressof(blob), len(raw)):
                raise OSError('UpdateResource RT_GROUP_ICON')
        ok = True
    finally:
        kernel.EndUpdateResourceW(handle, 0 if ok else 1)
    return ok


def set_exe_icon(path, ico, log=None, update=None):
    """Меняет иконку exe. Данные PyInstaller после PE-секций сохраняются и проверяются. Любая ошибка оставляет exe как был."""
    update = update or (_update if os.name == 'nt' else None)
    if update is None:
        return False
    path = str(path)
    work = path + '.icon_tmp'
    try:
        with open(path, 'rb') as handle:
            original = handle.read()
        overlay = original[pe_end(original):]
        shutil.copy2(path, work)
        if not update(work, ico):
            raise RuntimeError('обновление ресурсов не удалось')
        with open(work, 'rb') as handle:
            fresh = handle.read()
        end = pe_end(fresh)
        if not fresh.endswith(overlay) or len(fresh) < end + len(overlay):
            fresh = fresh[:end] + overlay
            with open(work, 'wb') as handle:
                handle.write(fresh)
        if pe_end(fresh) != end or fresh[end:] != overlay:
            raise RuntimeError('проверка файла не пройдена')
        os.replace(work, path)
        return True
    except Exception as exc:
        if log is not None:
            log.warning('Иконка exe не изменена: %s', exc)
        return False
    finally:
        try:
            if os.path.exists(work):
                os.remove(work)
        except OSError:
            pass
