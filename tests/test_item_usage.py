import unittest

from editor.item_usage import find_usage, describe_usage


def project():
    give = dict(type='give_item', item='item_001', count=1)
    check = dict(type='if', condition=dict(item='item_001', item_op='>=', item_value=1), then=[dict(type='take_item', item='item_001', count=1)], **{'else': []})
    page = dict(commands=[give, check], condition={})
    gated = dict(commands=[], condition=dict(item='item_001'))
    other = dict(commands=[dict(type='give_item', item='item_002', count=1)], condition={})
    maps = {'Комната': dict(events=[dict(id='e1', name='Сундук', x=2, y=3, pages=[page, gated]), dict(id='e2', x=0, y=0, pages=[other])])}
    items = {'item_001': dict(name='Ключ', on_use=[]), 'item_002': dict(name='Зелье', on_use=[dict(type='give_item', item='item_001', count=1)])}
    return dict(maps=maps, items=items)


class ItemUsage(unittest.TestCase):
    def test_finds_commands_conditions_and_use(self):
        places = find_usage(project(), 'item_001')
        self.assertEqual(len(places), 5)
        self.assertTrue(any('Дать предмет' in t and 'Сундук' in t and 'страница 1' in t for t in places))
        self.assertTrue(any('Забрать предмет' in t for t in places))
        self.assertTrue(any('условие' in t and 'страница 2' in t for t in places))
        self.assertTrue(any('Предмет «Зелье»' in t for t in places))

    def test_unused_item(self):
        self.assertEqual(find_usage(project(), 'item_999'), [])

    def test_other_item_only_in_its_event(self):
        places = find_usage(project(), 'item_002')
        self.assertEqual(len(places), 1)
        self.assertIn('«e2»', places[0])

    def test_description_is_limited(self):
        text = describe_usage('Ключ', ['место %d' % i for i in range(20)])
        self.assertIn('…и ещё 5.', text)
        self.assertIn('Ключ', text)


if __name__ == '__main__':
    unittest.main()
