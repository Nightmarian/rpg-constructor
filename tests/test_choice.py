import unittest
from pathlib import Path
from PIL import ImageChops
from project import storage
from project.schema import page, validate
from engine.world import World
from engine.scene import Scene
from editor.command_view_model import build_rows, describe, max_depth


class Choice(unittest.TestCase):

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.p = storage.load(self.root / 'assets' / 'demo_project.json', self.root)
        self.p['switches']['t1'] = 'Первый'
        self.p['switches']['t2'] = 'Второй'
        self.world = World(self.root, self.p)
        self.ev = self.world.map['events'][0]
        self.world.map['events'][:] = [self.ev]
        self.key = self.world.map_id + ':' + self.ev['id']

    def command(self, **extra):
        cmd = dict(type='choice', name='Н', text='Выбери', options=[dict(label='Да', commands=[dict(type='switch', flag='t1', operation='on')]), dict(label='Нет', commands=[dict(type='self_switch', flag='A', operation='on')])])
        cmd.update(extra)
        return cmd

    def run_event(self, *commands):
        self.ev['pages'] = [page('Диалог', 'none', 0, list(commands))]
        self.world.npcs.invalidate()
        self.world.start(self.ev)

    def test_first_option_and_wrap(self):
        w = self.world
        self.run_event(self.command())
        self.assertIsNotNone(w.choice)
        self.assertEqual(w.choice_view(), dict(labels=['Да', 'Нет'], index=0))
        w.choice_step(1)
        self.assertEqual(w.choice_view()['index'], 1)
        w.choice_step(1)
        self.assertEqual(w.choice_view()['index'], 0)
        w.choice_step(-1)
        self.assertEqual(w.choice_view()['index'], 1)
        w.choice_step(1)
        w.interact()
        self.assertTrue(w.flags.get('t1'))
        self.assertIsNone(w.choice)
        self.assertEqual(w.dialogue, [])

    def test_second_option(self):
        w = self.world
        self.run_event(self.command())
        w.choice_step(1)
        w.interact()
        self.assertTrue(w.self_flags.get(self.key + ':A'))
        self.assertFalse(w.flags.get('t1'))

    def test_commands_after_choice(self):
        w = self.world
        self.run_event(self.command(), dict(type='switch', flag='t2', operation='on'))
        self.assertFalse(w.flags.get('t2'))
        w.interact()
        self.assertTrue(w.flags.get('t1'))
        self.assertTrue(w.flags.get('t2'))

    def test_cancel(self):
        w = self.world
        self.run_event(self.command(cancel=[dict(type='self_switch', flag='B', operation='on')]))
        self.assertTrue(w.choice_cancelable())
        w.cancel_choice()
        self.assertTrue(w.self_flags.get(self.key + ':B'))
        self.assertIsNone(w.choice)

    def test_not_cancelable(self):
        w = self.world
        self.run_event(self.command())
        self.assertFalse(w.choice_cancelable())
        w.cancel_choice()
        self.assertIsNotNone(w.choice)

    def test_many_pages(self):
        w = self.world
        text = '\n'.join('строка' + str(i) for i in range(60))
        self.run_event(self.command(text=text))
        self.assertGreater(len(w.dialogue), 1)
        self.assertIsNone(w.choice_view())
        w.choice_step(1)
        self.assertEqual(w.choice['index'], 0)
        while len(w.dialogue) > 1:
            w.interact()
        self.assertEqual(len(w.dialogue), 1)
        self.assertIsNotNone(w.choice_view())

    def test_nested(self):
        w = self.world
        inner = self.command(text='Второй', options=[dict(label='А', commands=[dict(type='switch', flag='t2', operation='on')]), dict(label='Б', commands=[])])
        outer = self.command()
        outer['options'][0]['commands'] = [inner]
        self.run_event(outer)
        w.interact()
        self.assertFalse(w.flags.get('t1'))
        self.assertIsNotNone(w.choice)
        self.assertEqual(w.choice_view()['labels'], ['А', 'Б'])
        w.interact()
        self.assertTrue(w.flags.get('t2'))
        self.assertIsNone(w.choice)

    def test_snapshot_and_view_state(self):
        w = self.world
        self.run_event(self.command())
        self.assertEqual(w.snapshot(0.0)['choice'], w.choice_view())
        self.assertEqual(w.view_state()['choice'], w.choice_view())
        w.interact()
        self.assertIsNone(w.snapshot(0.0)['choice'])

    def test_scene_draws_options(self):
        scene = Scene(self.root, self.p)
        self.run_event(self.command())
        state = self.world.view_state()
        with_options = scene.draw(self.p, state, (960, 540))
        without = scene.draw(self.p, dict(state, choice=None), (960, 540))
        self.assertIsNotNone(ImageChops.difference(with_options, without).getbbox())
        self.world.choice_step(1)
        moved = scene.draw(self.p, self.world.view_state(), (960, 540))
        self.assertIsNotNone(ImageChops.difference(with_options, moved).getbbox())

    def test_validation(self):
        self.ev['pages'] = [page('Диалог', 'none', 0, [self.command(cancel=[])])]
        validate(self.p)
        good = self.command()['options']
        bad_values = [self.command(options=good[:1]), self.command(options=[dict(label='x', commands=[])] * 11), self.command(options='x'), self.command(cancel='x'), self.command(options=[dict(label=' ', commands=[]), dict(label='x', commands=[])]), self.command(options=[dict(label='я' * 61, commands=[]), dict(label='x', commands=[])]), self.command(options=[dict(label='a'), dict(label='b', commands=[])])]
        for bad in bad_values:
            self.ev['pages'][0]['commands'] = [bad]
            with self.assertRaises(ValueError):
                validate(self.p)

    def test_view_model(self):
        cmd = self.command(cancel=[])
        rows = build_rows([cmd], self.p, 100000, len)
        branch_rows = [r for r in rows if r['branch']]
        self.assertEqual([r['key'] for r in branch_rows], ['c0_o0', 'c0_o1', 'c0_cancel'])
        self.assertTrue(branch_rows[0]['text'].startswith('ВАРИАНТ 1: Да'))
        self.assertIs(branch_rows[0]['items'], cmd['options'][0]['commands'])
        self.assertIs(branch_rows[2]['items'], cmd['cancel'])
        self.assertIn('Выбор', describe(cmd, self.p))
        self.assertEqual(max_depth([cmd]), 2)
        inner = self.command()
        cmd['options'][0]['commands'] = [inner]
        self.assertEqual(max_depth([cmd]), 4)
