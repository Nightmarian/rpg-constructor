import json
import struct
import tempfile
import unittest
from array import array
from pathlib import Path

from editor.theme_preferences import load_language, save_language, save_theme, load_theme
from support import i18n

ROOT = Path(__file__).resolve().parents[1]
HEADER = 'Content-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);\n'


def build_mo(entries):
    messages = {key.encode('utf-8'): value.encode('utf-8') for key, value in entries.items()}
    keys = sorted(messages)
    offsets = []
    ids = strs = b''
    for key in keys:
        offsets.append((len(ids), len(key), len(strs), len(messages[key])))
        ids += key + b'\0'
        strs += messages[key] + b'\0'
    keystart = 7 * 4 + 16 * len(keys)
    valuestart = keystart + len(ids)
    koffsets, voffsets = [], []
    for o1, l1, o2, l2 in offsets:
        koffsets += [l1, o1 + keystart]
        voffsets += [l2, o2 + valuestart]
    head = struct.pack('Iiiiiii', 0x950412DE, 0, len(keys), 7 * 4, 7 * 4 + len(keys) * 8, 0, 0)
    return head + array('i', koffsets + voffsets).tobytes() + ids + strs


class Language(unittest.TestCase):

    def tearDown(self):
        i18n.setup(ROOT, 'ru', None, 'ru')

    def make_root(self, language='uk'):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name) / 'assets' / 'locales' / language / 'LC_MESSAGES'
        folder.mkdir(parents=True)
        entries = {'': HEADER, 'Добавить': 'Додати', 'Файл\0Файлы': 'файл\0файли\0файлів'}
        (folder / 'rpg.mo').write_bytes(build_mo(entries))
        return Path(tmp.name)

    def test_windows_language_ids(self):
        self.assertEqual(i18n.language_from_langid(0x0419), 'ru')
        self.assertEqual(i18n.language_from_langid(0x0422), 'uk')
        self.assertEqual(i18n.language_from_langid(0x0409), 'en')
        self.assertEqual(i18n.language_from_langid(0x0809), 'en')
        self.assertEqual(i18n.language_from_langid(0x0436), 'en')

    def test_locale_names(self):
        for name, expected in (('ru_RU', 'ru'), ('uk-UA', 'uk'), ('Ukrainian_Ukraine', 'uk'), ('Russian_Russia', 'ru'), ('en_GB.UTF-8', 'en'), ('de_DE', 'en'), ('', 'en'), (None, 'en')):
            self.assertEqual(i18n.language_from_locale_name(name), expected, name)

    def test_choice_prefers_user_setting_over_system(self):
        self.assertEqual(i18n.choose_language('auto', 'uk'), 'uk')
        self.assertEqual(i18n.choose_language('en', 'uk'), 'en')
        self.assertEqual(i18n.choose_language('broken', 'ru'), 'ru')
        self.assertEqual(i18n.choose_language('auto', 'fr'), 'en')

    def test_translation_is_used_when_catalog_exists(self):
        root = self.make_root('uk')
        self.assertEqual(i18n.setup(root, 'uk'), 'uk')
        self.assertEqual(i18n._('Добавить'), 'Додати')
        self.assertEqual(i18n._('Неизвестная строка'), 'Неизвестная строка')

    def test_ukrainian_plural_forms(self):
        root = self.make_root('uk')
        i18n.setup(root, 'uk')
        forms = {n: i18n.ngettext('Файл', 'Файлы', n) for n in (1, 2, 5, 11, 21, 22, 25, 101)}
        self.assertEqual(forms, {1: 'файл', 2: 'файли', 5: 'файлів', 11: 'файлів', 21: 'файл', 22: 'файли', 25: 'файлів', 101: 'файл'})

    def test_missing_catalog_keeps_source_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(i18n.setup(tmp, 'en'), 'en')
            self.assertEqual(i18n._('Добавить'), 'Добавить')
            self.assertEqual(i18n.pgettext('кнопка', 'Добавить'), 'Добавить')

    def test_broken_catalog_does_not_break_startup(self):
        root = self.make_root('uk')
        (root / 'assets' / 'locales' / 'uk' / 'LC_MESSAGES' / 'rpg.mo').write_bytes(b'not a catalog')
        self.assertEqual(i18n.setup(root, 'uk'), 'uk')
        self.assertEqual(i18n._('Добавить'), 'Добавить')

    def test_preference_round_trip_and_other_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'editor_settings.json'
            self.assertEqual(load_language(path), 'auto')
            save_theme(path, 'dark')
            save_language(path, 'uk')
            self.assertEqual(load_language(path), 'uk')
            self.assertEqual(load_theme(path), 'dark')
            with self.assertRaises(ValueError):
                save_language(path, 'xx')
            path.write_text('[1, 2]', encoding='utf-8')
            self.assertEqual(load_language(path), 'auto')
            path.write_text(json.dumps({'language': 'klingon'}), encoding='utf-8')
            self.assertEqual(load_language(path), 'auto')

    def test_menu_and_theme_use_the_view_menu_reference(self):
        menus = (ROOT / 'editor' / 'menus.py').read_text(encoding='utf-8')
        theme = (ROOT / 'editor' / 'theme.py').read_text(encoding='utf-8')
        self.assertIn('a.view_menu = sub', menus)
        self.assertIn('add_language_menu(a, sub)', menus)
        self.assertIn("getattr(self.a, 'view_menu', None)", theme)


if __name__ == '__main__':
    unittest.main()
