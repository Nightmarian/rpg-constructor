import copy
import unittest
from pathlib import Path

from engine.menu import Menu
from engine.menu_view import MenuView
from engine.world import World
from project import storage
from project.schema import condition_ok, validate


class Items(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.path = cls.root / 'assets' / 'guide_project.json'
        if not cls.path.exists():
            raise unittest.SkipTest('Мини-гайд не создан: python tools/make_guide.py')

    def setUp(self):
        self.p = storage.load(self.path, self.root)
        self.p['transition_seconds'] = 0
        self.w = World(self.root, self.p)

    def test_give_take_and_limit(self):
        w = self.w
        w.pending = [dict(type='give_item', item='item_004', count=50)]
        w.advance()
        self.assertEqual(w.item_count('item_004'), self.p['items']['item_004']['stack'])
        w.pending = [dict(type='take_item', item='item_004', count=3)]
        w.advance()
        self.assertEqual(w.item_count('item_004'), self.p['items']['item_004']['stack'] - 3)
        w.pending = [dict(type='take_item', item='item_004', count=999)]
        w.advance()
        self.assertEqual(w.item_count('item_004'), 0)

    def test_saved_with_game(self):
        self.w.change_item('item_001', 1)
        state = self.w.save_state()
        other = World(self.root, self.p)
        other.load_state(state)
        self.assertEqual(other.item_count('item_001'), 1)

    def test_use_consumes_and_runs_commands(self):
        w = self.w
        w.change_item('item_004', 2)
        self.assertTrue(w.use_item('item_004'))
        self.assertEqual(w.item_count('item_004'), 1)
        self.assertEqual(w.flags['var:var_001'], 1)
        self.assertTrue(w.dialogue)

    def test_unusable_or_missing(self):
        w = self.w
        self.assertFalse(w.use_item('item_004'))
        w.change_item('item_003', 1)
        self.assertFalse(w.use_item('item_003'))
        self.assertEqual(w.item_count('item_003'), 1)

    def test_condition_and_text(self):
        w = self.w
        condition = {'item': 'item_001', 'item_op': '>=', 'item_value': 1}
        self.assertFalse(condition_ok(condition, w.flags, {}))
        w.change_item('item_001', 1)
        self.assertTrue(condition_ok(condition, w.flags, {}))
        w.change_item('item_004', 3)
        self.assertEqual(w.fill_vars('Конфет: {item_004}'), 'Конфет: 3')

    def test_parallel_block_gives_item(self):
        w = self.w
        w.pending = [dict(type='parallel', commands=[dict(type='give_item', item='item_002', count=1), dict(type='text', name='', text='Получено')])]
        w.advance()
        self.assertEqual(w.item_count('item_002'), 1)
        self.assertTrue(w.dialogue)

    def test_validation(self):
        broken = copy.deepcopy(self.p)
        broken['items']['item_001']['stack'] = 0
        with self.assertRaises(ValueError):
            validate(broken)
        broken = copy.deepcopy(self.p)
        broken['maps']['Холл']['events'][0]['pages'][0]['commands'].append(dict(type='give_item', item='item_999', count=1))
        with self.assertRaises(ValueError):
            validate(broken)

    def test_inventory_screen_builds_and_renders(self):
        w = self.w
        for key in ('item_001', 'item_002', 'item_004'):
            w.change_item(key, 1)
        menu = Menu.__new__(Menu)
        menu.project = self.p
        menu.world = w
        menu.view = MenuView(self.root, self.p)
        menu.screen = 'items'
        menu.index = 0
        menu.sound = lambda kind: None
        menu.changed = lambda: None
        items = menu.items_list()
        ids = [i['id'] for i in items]
        keys = [i.get('key_id') for i in items]
        for expected in ('item_001', 'item_002', 'item_004'):
            self.assertIn(expected, keys)
        for expected in ('desc', 'use', 'back'):
            self.assertIn(expected, ids)
        image = menu.view.render(items, 0, (960, 540), opaque=False, heading=menu.view.heading('items'), notice='', labels=None)
        self.assertEqual(image.size, (960, 540))
        empty = World(self.root, self.p)
        menu.world = empty
        menu.inv_sel = None
        items = menu.items_list()
        self.assertIn('desc', [i['id'] for i in items])
        menu.view.render(items, 0, (960, 540), opaque=False, heading=menu.view.heading('items'), notice='', labels=None)


if __name__ == '__main__':
    unittest.main()
