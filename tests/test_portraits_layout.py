import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'editor' / 'portraits_ui.py'


class PortraitsLayout(unittest.TestCase):

    def setUp(self):
        self.text = SOURCE.read_text(encoding='utf-8')

    def test_source_compiles(self):
        ast.parse(self.text)

    def test_place_all_button_is_gone(self):
        self.assertNotIn('place_all', self.text)
        self.assertNotIn('Размещение всем', self.text)

    def test_other_placement_buttons_remain(self):
        for label in ('Слева', 'По центру', 'Справа', 'Низ экрана', 'Отзеркалить'):
            self.assertIn(label, self.text)

    def test_both_lists_share_one_row_so_they_have_equal_height(self):
        self.assertIn('char_list.grid(row=1, column=0, sticky=\'nsew\')', self.text)
        self.assertIn('pose_list.grid(row=1, column=2, sticky=\'nsew\')', self.text)
        self.assertIn('cols.rowconfigure(1, weight=1)', self.text)

    def test_buttons_of_both_columns_start_on_the_same_row(self):
        self.assertEqual(self.text.count('grid(row=2 + number, column='), 2)
        self.assertIn('grid(row=2 + number, column=0', self.text)
        self.assertIn('grid(row=2 + number, column=2', self.text)

    def test_no_widget_mixes_pack_and_grid_in_one_parent(self):
        tree = ast.parse(self.text)
        used = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ('pack', 'grid'):
                target = node.func.value
                if isinstance(target, ast.Call) and target.args and isinstance(target.args[0], ast.Name):
                    used.setdefault(target.args[0].id, set()).add(node.func.attr)
        for parent, managers in used.items():
            self.assertEqual(len(managers), 1, parent)


if __name__ == '__main__':
    unittest.main()
