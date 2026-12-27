import logging
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


class LateWidgets(unittest.TestCase):

    def test_widget_created_after_window_opened_gets_theme_colors(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        from editor.theme import ThemeManager
        with tempfile.TemporaryDirectory() as d:
            menu = tk.Menu(root)
            view = tk.Menu(menu, tearoff=False)
            menu.add_cascade(label='Вид', menu=view)
            root.configure(menu=menu)
            theme = ThemeManager(SimpleNamespace(window=root, root=Path(d), log=logging.getLogger('test'), invalidate=lambda: None))
            theme.install()
            theme.choice.set('dark')
            theme.change()
            window = tk.Toplevel(root)
            root.update()
            root.update()
            late = tk.Text(window, height=3)
            late.pack()
            box = tk.Listbox(window, height=3)
            box.pack()
            root.update()
            root.update()
            self.assertEqual(late.cget('background'), theme.colors['field'])
            self.assertEqual(late.cget('foreground'), theme.colors['fg'])
            self.assertEqual(box.cget('background'), theme.colors['field'])


if __name__ == '__main__':
    unittest.main()
