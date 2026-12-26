import unittest
from types import SimpleNamespace

from editor.theme import ThemeManager


class MenuBarClick(unittest.TestCase):
    def fake(self, is_open, owner):
        calls = []
        dropdown = SimpleNamespace(is_open=lambda: is_open, owner=owner, close=lambda: calls.append('close'))
        return SimpleNamespace(dropdown=dropdown, open_menu=lambda w, m: calls.append('open')), calls

    def test_click_on_open_menu_keeps_it_open(self):
        widget = object()
        fake, calls = self.fake(True, widget)
        ThemeManager.click(fake, widget, object())
        self.assertEqual(calls, [])

    def test_click_on_closed_menu_opens_it(self):
        fake, calls = self.fake(False, None)
        ThemeManager.click(fake, object(), object())
        self.assertEqual(calls, ['open'])

    def test_click_on_other_label_opens_its_menu(self):
        fake, calls = self.fake(True, object())
        ThemeManager.click(fake, object(), object())
        self.assertEqual(calls, ['open'])


if __name__ == '__main__':
    unittest.main()
