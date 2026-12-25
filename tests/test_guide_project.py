import re
import unittest
from pathlib import Path

from project import storage
from engine.world import World, AND_TARGETS
from engine.scene import Scene

MEDIA = ('show_image', 'show_video', 'sound')


def lists(items):
    yield items
    for c in items:
        for key in ('then', 'else', 'cancel', 'commands'):
            if isinstance(c.get(key), list):
                yield from lists(c[key])
        for option in c.get('options') or []:
            yield from lists(option['commands'])


def commands(items):
    for group in lists(items):
        yield from group


def drain(w, pick):
    for _ in range(600):
        w.wait_until = 0.0
        w.interact_cooldown = 0.0
        w.save_request = None
        if w.hero_fade:
            w._update_hero_fade(99.0)
        if w.transition.active:
            w.transition.update(99.0, w._transfer)
        if w.choice is not None:
            if pick == 'cancel':
                if w.choice_cancelable() or w.choice['cancel'] is not None:
                    w.dialogue = w.dialogue[-1:]
                    w.page_started = -1e9
                    w.finish_choice(w.choice['cancel'] or [])
                    continue
            else:
                w.choice['index'] = min(pick, len(w.choice['labels']) - 1)
        if w.dialogue:
            w.page_started = -1e9
            w.interact()
        w.images.clear()
        if w.scene_open():
            w.close_scene()
        w.advance()
        if not (w.pending or w.dialogue or w.choice is not None or w.transition.active or w.hero_fade):
            return True
    return False


class GuideProject(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.path = cls.root / 'assets' / 'guide_project.json'
        if not cls.path.exists():
            raise unittest.SkipTest('Мини-гайд не создан: python tools/make_guide.py')

    def setUp(self):
        self.p = storage.load(self.path, self.root)
        self.p['transition_seconds'] = 0

    def test_files_exist(self):
        for mid, m in self.p['maps'].items():
            self.assertTrue(Path(m['image']).is_file(), mid)
            if m.get('music'):
                self.assertTrue(Path(m['music']).is_file(), mid)
            for e in m['events']:
                for pg in e['pages']:
                    for c in commands(pg['commands']):
                        if c['type'] in MEDIA:
                            self.assertTrue(Path(c['file']).is_file(), c['file'])
        for key, item in self.p.get('items', {}).items():
            self.assertTrue(Path(item['icon']).is_file(), key)
        for face in self.p['faces'].values():
            for emotion in face['emotions']:
                self.assertTrue(Path(emotion['file']).is_file())

    def test_transfers_and_texts(self):
        for mid, m in self.p['maps'].items():
            for e in m['events']:
                for pg in e['pages']:
                    for c in commands(pg['commands']):
                        if c['type'] == 'transfer':
                            target = self.p['maps'][c['target']]
                            self.assertNotIn([c['tx'], c['ty']], target['blocked'], (mid, e['id']))
                        if c['type'] == 'text':
                            for key in re.findall(r'\{(var_\d+)\}', c['text']):
                                self.assertIn(key, self.p['variables'])

    def test_and_followed_by_allowed(self):
        for m in self.p['maps'].values():
            for e in m['events']:
                for pg in e['pages']:
                    for group in lists(pg['commands']):
                        for i, c in enumerate(group):
                            if c['type'] == 'and':
                                self.assertLess(i + 1, len(group))
                                self.assertIn(group[i + 1]['type'], AND_TARGETS)

    def test_every_map_draws(self):
        scene = Scene(self.root, self.p)
        w = World(self.root, self.p)
        for mid in self.p['maps']:
            w.map_id = mid
            self.assertEqual(scene.draw(self.p, w.snapshot(0), [960, 540]).size, (960, 540), mid)

    def test_every_page_runs(self):
        errors = []
        for mid, m in self.p['maps'].items():
            for e in m['events']:
                for pg in e['pages']:
                    for pick in (0, 1, 2, 3, 'cancel'):
                        w = World(self.root, self.p)
                        w.map_id = mid
                        single = dict(e, pages=[dict(pg, condition={})])
                        try:
                            w.start(single)
                            if not drain(w, pick):
                                errors.append('%s / %s / %s: не завершилось' % (mid, e['id'], pg['name']))
                        except Exception as exc:
                            errors.append('%s / %s / %s: %r' % (mid, e['id'], pg['name'], exc))
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
