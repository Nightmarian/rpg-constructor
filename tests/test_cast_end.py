import types
import unittest
from engine.world import World


def idle(**changes):
    state = dict(portraits=[dict(char='c1')], pending=[], dialogue=[], choice=None, wait_until=0.0, transition=types.SimpleNamespace(active=False), busy=False)
    state.update(changes)
    world = World.__new__(World)
    for key, value in state.items():
        if key != 'busy':
            setattr(world, key, value)
    world._busy = lambda: state['busy']
    return world


class CastEnds(unittest.TestCase):

    def test_cast_is_cleared_when_the_world_is_idle(self):
        world = idle()
        self.assertTrue(world.clear_idle_cast())
        self.assertEqual(world.portraits, [])

    def test_cast_stays_while_the_conversation_goes_on(self):
        for changes in (dict(pending=[dict(type='text')]), dict(dialogue=[dict(text='Привет')]), dict(choice=dict(index=0)), dict(wait_until=5.0), dict(transition=types.SimpleNamespace(active=True)), dict(busy=True)):
            world = idle(**changes)
            self.assertFalse(world.clear_idle_cast(), changes)
            self.assertEqual(len(world.portraits), 1, changes)

    def test_nothing_to_clear(self):
        world = idle(portraits=[])
        self.assertFalse(world.clear_idle_cast())


if __name__ == '__main__':
    unittest.main()
