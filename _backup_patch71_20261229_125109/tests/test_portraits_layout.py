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

    def test_list_buttons_are_packed_before_the_lists(self):
        self.assertIn('before=char_list', self.text)
        self.assertIn('before=pose_list', self.text)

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
