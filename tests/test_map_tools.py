import copy
import unittest
from pathlib import Path
from editor import map_tools
from project import storage
from project.schema import page, validate

def transfer(target):
    return dict(type='transfer', target=target, tx=0, ty=0, direction=0)

def make_project():
    first = dict(id='e1', name='e1', x=0, y=0, pages=[dict(commands=[transfer('b'), dict(type='if', condition={}, then=[transfer('c')], **{'else': []}), dict(type='choice', options=[dict(label='x', commands=[transfer('b')]), dict(label='y', commands=[])], cancel=[transfer('b')])])])
    second = dict(id='e2', name='e2', x=1, y=0, pages=[dict(commands=[transfer('a')])])
    return dict(start_map='a', switches={'s': 'S'}, faces={'f': {}}, maps={'a': dict(events=[first]), 'b': dict(events=[second]), 'c': dict(events=[])})


class MapToolsTests(unittest.TestCase):

    def test_rename_updates_every_link_and_keeps_order(self):
        p = make_project()
        changed = map_tools.rename_map(p, 'b', 'kitchen')
        self.assertEqual(changed, 3)
        self.assertEqual(list(p['maps']), ['a', 'kitchen', 'c'])
        commands = p['maps']['a']['events'][0]['pages'][0]['commands']
        self.assertEqual(commands[0]['target'], 'kitchen')
        self.assertEqual(commands[2]['options'][0]['commands'][0]['target'], 'kitchen')
        self.assertEqual(commands[2]['cancel'][0]['target'], 'kitchen')
        self.assertEqual(commands[1]['then'][0]['target'], 'c')

    def test_rename_start_map(self):
        p = make_project()
        map_tools.rename_map(p, 'a', 'home')
        self.assertEqual(p['start_map'], 'home')
        self.assertEqual(p['maps']['b']['events'][0]['pages'][0]['commands'][0]['target'], 'home')

    def test_rename_rejects_bad_names(self):
        p = make_project()
        with self.assertRaises(ValueError):
            map_tools.rename_map(p, 'a', 'b')
        with self.assertRaises(ValueError):
            map_tools.rename_map(p, 'a', '   ')
        self.assertEqual(map_tools.rename_map(p, 'a', 'a'), 0)

    def test_links_to(self):
        p = make_project()
        self.assertEqual(map_tools.links_to(p, 'b'), (3, ['a']))
        self.assertEqual(map_tools.links_to(p, 'c'), (1, ['a']))
        self.assertEqual(map_tools.links_to(p, 'a'), (1, ['b']))

    def test_delete_needs_permission_to_drop_links(self):
        p = make_project()
        with self.assertRaises(ValueError):
            map_tools.delete_map(p, 'b')
        self.assertIn('b', p['maps'])

    def test_delete_removes_links_and_moves_start_map(self):
        p = make_project()
        removed = map_tools.delete_map(p, 'a', drop_links=True)
        self.assertEqual(removed, 1)
        self.assertEqual(list(p['maps']), ['b', 'c'])
        self.assertEqual(p['start_map'], 'b')
        self.assertEqual(p['maps']['b']['events'][0]['pages'][0]['commands'], [])

    def test_delete_nested_links(self):
        p = make_project()
        self.assertEqual(map_tools.delete_map(p, 'b', drop_links=True), 3)
        commands = p['maps']['a']['events'][0]['pages'][0]['commands']
        self.assertEqual(len(commands), 2)
        self.assertEqual(commands[1]['options'][0]['commands'], [])
        self.assertEqual(commands[1]['cancel'], [])

    def test_last_map_cannot_be_deleted(self):
        p = dict(start_map='a', maps={'a': dict(events=[])})
        with self.assertRaises(ValueError):
            map_tools.delete_map(p, 'a', drop_links=True)

    def test_empty_project(self):
        template = make_project()
        original = copy.deepcopy(template)
        new_map = dict(events=[])
        p = map_tools.empty_project(template, 'start', new_map)
        self.assertEqual(template, original)
        self.assertEqual(list(p['maps']), ['start'])
        self.assertEqual(p['start_map'], 'start')
        self.assertEqual(p['switches'], {})
        self.assertEqual(p['faces'], {})


class DemoProjectStaysValid(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        first = next(iter(self.p['maps']))
        self.p['maps']['second'] = copy.deepcopy(self.p['maps'][first])
        self.p['maps']['second']['events'] = []
        self.first = first
        link = dict(id='link_test', name='link', x=0, y=0, pages=[page(commands=[dict(type='transfer', target='second', tx=0, ty=0, direction=0)])])
        self.p['maps'][first]['events'] = [link]

    def test_rename_keeps_the_project_valid(self):
        map_tools.rename_map(self.p, 'second', 'new_name')
        validate(self.p)

    def test_delete_keeps_the_project_valid(self):
        map_tools.delete_map(self.p, 'second', drop_links=True)
        validate(self.p)

    def test_empty_project_is_valid(self):
        template = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        old = template['maps'][next(iter(template['maps']))]
        new_map = dict(width=old['width'], height=old['height'], tile_size=old['tile_size'], image=old['image'], image_size=old['image_size'], spawn=list(old['spawn']), blocked=[], events=[], objects=[])
        validate(map_tools.empty_project(template, 'first', new_map))


if __name__ == '__main__':
    unittest.main()
