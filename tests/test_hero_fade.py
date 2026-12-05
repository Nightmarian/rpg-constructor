import copy
import time
import unittest
from pathlib import Path
from project import storage
from project.schema import page, validate
from engine.scene import Scene
from engine.world import World

FLAG = {'type': 'switch', 'flag': 'done', 'operation': 'on'}
SIZE = (4000, 4000)


def fade_out(seconds=0.2):
    return {'type': 'fade_out', 'seconds': seconds}


def fade_in(seconds=0.2):
    return {'type': 'fade_in', 'seconds': seconds}


def pause(seconds):
    return {'type': 'wait', 'seconds': seconds}


class HeroAndFade(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.w = World(self.root, self.p)
        self.w.event_key = self.w.map_id + ':test'

    def run_commands(self, commands):
        self.w.pending = [dict(c) for c in commands]
        self.w.advance()

    def tick(self, dt=0.3):
        self.w.update(set(), dt, SIZE, False)

    def test_hide_and_show_hero_flag(self):
        self.run_commands([{'type': 'hide_hero'}])
        self.assertTrue(self.w.hero_hidden)
        self.assertTrue(self.w.view_state()['hero_hidden'])
        self.assertTrue(self.w.snapshot(0.0)['hero_hidden'])
        self.run_commands([{'type': 'show_hero'}])
        self.assertFalse(self.w.hero_hidden)

    def test_hidden_hero_is_not_drawn(self):
        scene = Scene(self.root, self.p)
        shown = scene.draw(self.p, self.w.view_state(), (320, 180))
        self.w.hero_hidden = True
        hidden = scene.draw(self.p, self.w.view_state(), (320, 180))
        self.assertNotEqual(shown.tobytes(), hidden.tobytes())
        editor = scene.draw(self.p, self.w.view_state(), (320, 180), editor=True)
        self.w.hero_hidden = False
        self.assertEqual(editor.tobytes(), scene.draw(self.p, self.w.view_state(), (320, 180), editor=True).tobytes())

    def test_hidden_hero_does_not_walk(self):
        self.run_commands([{'type': 'hide_hero'}])
        x = self.w.player.x
        self.w.update({'d'}, 0.5, SIZE, False)
        self.assertEqual(self.w.player.x, x)

    def test_wait_delays_next_commands(self):
        self.run_commands([{'type': 'hide_hero'}, pause(0.25), {'type': 'show_hero'}, FLAG])
        self.assertTrue(self.w.hero_hidden)
        self.assertNotIn('done', self.w.flags)
        self.tick(0.1)
        self.assertTrue(self.w.hero_hidden)
        self.assertNotIn('done', self.w.flags)
        time.sleep(0.3)
        self.tick(0.1)
        self.assertFalse(self.w.hero_hidden)
        self.assertTrue(self.w.flags.get('done'))

    def test_wait_blocks_movement(self):
        self.run_commands([pause(0.3)])
        x = self.w.player.x
        self.w.update({'d'}, 0.1, SIZE, False)
        self.assertEqual(self.w.player.x, x)

    def test_fade_out_waits_then_holds_black(self):
        self.run_commands([fade_out(0.2), {'type': 'show_hero'}, FLAG, {'type': 'text', 'name': '', 'text': 'x'}])
        self.assertTrue(self.w.transition.active)
        self.assertNotIn('done', self.w.flags)
        self.tick(0.3)
        self.assertTrue(self.w.flags.get('done'))
        self.assertTrue(self.w.transition.holding)
        self.assertEqual(self.w.transition.alpha, 1.0)
        self.assertTrue(self.w.dialogue)

    def test_commands_run_while_black(self):
        self.run_commands([fade_out(0.1), {'type': 'hide_hero'}, FLAG, fade_in(0.1)])
        self.tick(0.2)
        self.assertTrue(self.w.hero_hidden)
        self.assertTrue(self.w.flags.get('done'))
        self.tick(0.2)
        self.assertEqual(self.w.transition.phase, 'idle')
        self.assertEqual(self.w.transition.alpha, 0.0)

    def test_black_is_released_when_the_event_ends(self):
        self.run_commands([fade_out(0.1)])
        self.tick(0.2)
        self.assertEqual(self.w.transition.phase, 'from_black')
        self.tick(1.0)
        self.assertEqual(self.w.transition.phase, 'idle')

    def test_instant_fade(self):
        self.run_commands([fade_out(0), {'type': 'text', 'name': '', 'text': 'x'}])
        self.assertTrue(self.w.transition.holding)
        self.assertTrue(self.w.dialogue)
        self.w.dialogue.clear()
        self.run_commands([fade_in(0)])
        self.assertEqual(self.w.transition.phase, 'idle')

    def test_fade_in_without_black_makes_a_flash(self):
        self.run_commands([fade_in(0.4), FLAG])
        self.assertEqual(self.w.transition.phase, 'flash')
        self.tick(0.2)
        self.assertGreater(self.w.transition.flash_alpha, 0.0)
        self.tick(0.3)
        self.assertEqual(self.w.transition.phase, 'idle')
        self.assertEqual(self.w.transition.flash_alpha, 0.0)
        self.assertTrue(self.w.flags.get('done'))

    def test_flash_is_drawn_white(self):
        scene = Scene(self.root, self.p)
        self.run_commands([fade_in(0.4), FLAG])
        self.tick(0.2)
        state = self.w.view_state()
        state['dialogue'] = []
        frame = scene.draw(self.p, state, (160, 90))
        self.assertEqual(frame.getextrema(), ((255, 255), (255, 255), (255, 255)))

    def test_instant_flash_does_nothing(self):
        self.run_commands([fade_in(0), FLAG])
        self.assertEqual(self.w.transition.phase, 'idle')
        self.assertTrue(self.w.flags.get('done'))

    def test_dialogue_is_not_dimmed(self):
        scene = Scene(self.root, self.p)
        self.run_commands([fade_out(0), {'type': 'text', 'name': '', 'text': 'Привет, это текст на чёрном'}])
        frame = scene.draw(self.p, self.w.view_state(), (480, 270))
        self.assertGreater(max(frame.getdata()), (0, 0, 0))

    def test_black_frame(self):
        scene = Scene(self.root, self.p)
        self.run_commands([fade_out(0)])
        state = self.w.view_state()
        state['dialogue'] = []
        frame = scene.draw(self.p, state, (160, 90))
        self.assertEqual(frame.getextrema(), ((0, 0), (0, 0), (0, 0)))


class CommandValidation(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)

    def check(self, commands):
        p = copy.deepcopy(self.p)
        first = next(iter(p['maps']))
        p['maps'][first]['events'].append(dict(id='fx_test', name='fx', x=0, y=0, pages=[page(commands=commands)]))
        return validate(p)

    def test_valid_commands(self):
        self.check([{'type': 'hide_hero'}, {'type': 'show_hero'}, {'type': 'wait', 'seconds': 1.5}, {'type': 'fade_out', 'seconds': 0.5}, {'type': 'fade_in', 'seconds': 0}, {'type': 'fade_in'}])

    def test_bad_seconds(self):
        for kind in ('fade_out', 'fade_in', 'wait'):
            for value in (-1, 11, 'x', float('nan')):
                with self.assertRaises(ValueError):
                    self.check([{'type': kind, 'seconds': value}])


if __name__ == '__main__':
    unittest.main()
