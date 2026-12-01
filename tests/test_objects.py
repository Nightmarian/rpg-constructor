import copy
import tempfile
import unittest
from pathlib import Path
from project import storage
from project.migrate import convert
from project.schema import validate

def definition(graphics, **extra):
    data = dict(name='Tree', profile=graphics, layer='above', blend='normal', opacity=1.0, sort_offset=0, frame=0, zones=[[-10, -5, 20, 10]])
    data.update(extra)
    return data

class ObjectData(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.base = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.profile = next((k for k, s in self.base['profiles'].items() if s['kind'] == 'object'))
        self.map_id = next(iter(self.base['maps']))

    def project(self, defs=None, objects=None):
        p = copy.deepcopy(self.base)
        p['object_defs'] = {'tree': definition(self.profile)} if defs is None else defs
        p['maps'][self.map_id]['objects'] = [{'id': 't1', 'def': 'tree', 'x': 100.5, 'y': 200}] if objects is None else objects
        return p

    def test_new_format(self):
        self.assertEqual(self.base['format_version'], 8)
        self.assertEqual(self.base['object_defs'], {})
        self.assertTrue(all((m['objects'] == [] for m in self.base['maps'].values())))

    def test_v7_is_upgraded(self):
        old = copy.deepcopy(self.base)
        old['format_version'] = 7
        del old['object_defs']
        for m in old['maps'].values():
            del m['objects']
        new = convert(old)
        self.assertEqual(new['format_version'], 8)
        self.assertEqual(new['object_defs'], {})
        self.assertTrue(all((m['objects'] == [] for m in new['maps'].values())))
        self.assertEqual(old['format_version'], 7)
        self.assertNotIn('object_defs', old)

    def test_valid_objects_roundtrip(self):
        p = self.project()
        validate(p)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'project.json'
            storage.save(path, p)
            self.assertEqual(storage.load(path, self.root), p)

    def test_all_layers_and_blends_accepted(self):
        for layer in ('below', 'normal', 'above'):
            for blend in ('normal', 'multiply', 'screen', 'add'):
                with self.subTest(layer=layer, blend=blend):
                    validate(self.project(defs={'tree': definition(self.profile, layer=layer, blend=blend)}))

    def test_invalid_definitions(self):
        cases = [dict(layer='top'), dict(blend='burn'), dict(opacity=1.5), dict(opacity=-0.1), dict(opacity=float('nan')), dict(opacity=True), dict(sort_offset=float('inf')), dict(zones=[[0, 0, 0, 5]]), dict(zones=[[0, 0, 5]]), dict(zones='all'), dict(zones=[[0, 0, 5, 5]] * 33), dict(profile='missing'), dict(profile=self.base['hero']), dict(frame=999), dict(frame=True), dict(name=5)]
        for case in cases:
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    validate(self.project(defs={'tree': definition(self.profile, **case)}))

    def test_invalid_library(self):
        with self.assertRaises(ValueError):
            validate(self.project(defs=[]))
        with self.assertRaises(ValueError):
            validate(self.project(defs={'': definition(self.profile)}, objects=[]))

    def test_invalid_instances(self):
        good = {'id': 't1', 'def': 'tree', 'x': 1, 'y': 2}
        cases = [dict(good, id=''), dict(good, **{'def': 'nope'}), dict(good, x=float('nan')), dict(good, y=None), dict(good, x='1')]
        for case in cases:
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    validate(self.project(objects=[case]))
        with self.assertRaises(ValueError):
            validate(self.project(objects=[good, dict(good)]))
        with self.assertRaises(ValueError):
            validate(self.project(objects='tree'))

    def test_object_may_lie_outside_map(self):
        validate(self.project(objects=[{'id': 'far', 'def': 'tree', 'x': -500, 'y': 99999}]))
