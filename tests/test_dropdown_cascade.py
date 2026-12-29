import logging
import tkinter as tk
import unittest

from editor.dropdown import Dropdown

COLORS = dict(panel='#222222', fg='#ffffff', muted='#888888', hover='#444444')


class DropdownCascade(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.withdraw()
        self.var = tk.StringVar(self.root, value='ru')
        self.menu = tk.Menu(self.root, tearoff=False)
        self.sub = tk.Menu(self.menu, tearoff=False)
        self.sub.add_radiobutton(label='Русский', value='ru', variable=self.var)
        self.sub.add_radiobutton(label='English', value='en', variable=self.var)
        self.menu.add_command(label='One')
        self.menu.add_cascade(label='Lang', menu=self.sub)
        self.anchor = tk.Label(self.root, text='x')
        self.anchor.pack()
        self.dd = Dropdown(self.root, lambda: COLORS, logging.getLogger('test'))

    def tearDown(self):
        self.dd.close()
        self.root.destroy()

    def row_frame(self, index):
        body = self.dd.top.winfo_children()[0]
        return body.winfo_children()[index]

    def test_submenu_opens_and_closes(self):
        self.assertTrue(self.dd.show(self.anchor, self.menu))
        self.assertTrue(self.dd.open_child(self.menu, 1, self.row_frame(1), 0))
        self.assertEqual(len(self.dd.levels), 2)
        self.dd.close_below(0)
        self.assertEqual(len(self.dd.levels), 1)
        self.dd.close()
        self.assertFalse(self.dd.is_open())

    def test_choose_in_submenu_invokes_entry(self):
        self.dd.show(self.anchor, self.menu)
        self.dd.open_child(self.menu, 1, self.row_frame(1), 0)
        self.dd.choose(self.sub, 1, 'radiobutton', None, 1, None)
        self.root.update()
        self.assertEqual(self.var.get(), 'en')
        self.assertFalse(self.dd.is_open())


if __name__ == '__main__':
    unittest.main()
