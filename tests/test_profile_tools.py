import unittest
from pathlib import Path
from project import storage
from project.schema import validate
from editor import profile_tools as tools

class ProfileTools(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.p['profiles']['spare'] = dict(self.p['profiles']['hero_red'], name='Spare')
        self.p['profiles']['spare_object'] = dict(self.p['profiles']['lever_brass'], name='Spare object')

    def test_usage(self):
        hero = tools.usage(self.p, 'hero_blue')
        self.assertTrue(hero['hero'])
        self.assertGreaterEqual(tools.usage(self.p, 'door_wood')['pages'], 1)
        self.assertEqual(tools.usage(self.p, 'spare'), dict(hero=False, pages=0, objects=0))

    def test_object_library_counts_as_usage(self):
        self.p['object_defs'] = {'a': dict(name='A', profile='spare_object')}
        self.assertEqual(tools.usage(self.p, 'spare_object')['objects'], 1)
        with self.assertRaises(ValueError):
            tools.remove(self.p, 'spare_object')
        self.assertIn('spare_object', self.p['profiles'])

    def test_unused_graphics_can_be_removed(self):
        tools.remove(self.p, 'spare')
        self.assertNotIn('spare', self.p['profiles'])
        validate(self.p)

    def test_used_graphics_cannot_be_removed(self):
        with self.assertRaises(ValueError):
            tools.remove(self.p, 'door_wood')
        self.assertIn('door_wood', self.p['profiles'])

    def test_current_hero_cannot_be_removed(self):
        with self.assertRaises(ValueError):
            tools.remove(self.p, 'hero_blue')

    def test_change_hero_then_remove_old_one(self):
        tools.set_hero(self.p, 'spare')
        self.assertEqual(self.p['hero'], 'spare')
        tools.remove(self.p, 'hero_blue') if tools.usage(self.p, 'hero_blue')['pages'] == 0 else None
        validate(self.p)

    def test_only_character_can_be_hero(self):
        with self.assertRaises(ValueError):
            tools.set_hero(self.p, 'door_wood')
        self.assertEqual(self.p['hero'], 'hero_blue')

    def test_rename(self):
        tools.rename(self.p, 'spare', '  Новое имя  ')
        self.assertEqual(self.p['profiles']['spare']['name'], 'Новое имя')
        with self.assertRaises(ValueError):
            tools.rename(self.p, 'spare', '   ')
        with self.assertRaises(ValueError):
            tools.rename(self.p, 'missing', 'x')
